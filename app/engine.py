"""Runs a check: alarm, question, neighbour, volunteer. Plain code decides everything here.

Rules that never bend:
- A home turns safe only when a person says so: the resident, the neighbour, the volunteer at the door, or the officer.
- Silence is never "safe". Three calls, then the two neighbours they named, then somebody goes to the door.
- Many silent homes at once look like a dead phone network: the riskiest are visited first, not all at once.
- The most urgent home gets the nearest free volunteer whose vehicle can do the job.
"""

import asyncio
import base64
import logging
import math
import random
import re
import sqlite3
import time

from pydantic import ValidationError

from app import ears, lines, push, sarvam, voice
from app.sarvam import ProviderError
from app.world import areas, NEEDS, REASONS, SCRIPT, SPEED, Drill, Home, Line, Said, Status, Volunteer, colony

log = logging.getLogger("safeah")


# What a home may choose to tell us, and how much sooner it is visited because of it.
CARE = {"old": ("Older person at home", 3), "alone": ("Lives alone", 3), "walk": ("Somebody cannot walk", 8), "breath": ("Breathing illness", 8),
        "baby": ("Pregnant, or a baby at home", 8)}
TO_SHELTER = {"walk", "ride", "route", "water"}  # needs that end at the shelter, not at the door


class Engine:
    # Seconds. Tests make them short.
    RING = 14        # how long one call rings
    RING_CLOSED = 28 # longer when the page is closed: they must see the notification and open it
    CALLS = 3        # calls before silence counts as a sign of trouble
    MANY = 4         # this many phones silent together, and at least a third: the network is probably down
    REPLY = 16       # how long to wait for an answer after a question
    WALK = 120       # how long before somebody who left is asked if they reached the shelter
    BREATH = 1.6     # how long to wait for the rest of an unfinished sentence
    READ = 1 / 14    # time to hear one letter of the question
    PACE = 1.0       # speed of the scripted people

    def __init__(self, path: str, hub):
        self.hub = hub
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS drills (key TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.drills = {}
        for k, b in self.db.execute("SELECT key, body FROM drills"):
            try:
                self.drills[k] = Drill.model_validate_json(b)
            except ValidationError:
                log.warning("A drill saved by an older version was skipped.")
        for d in self.drills.values():
            for person in (*d.homes, *d.volunteers):
                person.armed = False
        self.tasks: set[asyncio.Task] = set()
        self.kept: dict[str, set[str]] = {}    # lines a phone already holds, by person
        self.offers: dict[str, list[str]] = {}  # lines it may fetch
        self.reply: dict[str, list[str]] = {}  # the AI's answer to what was just said, by person
        self.waiting: dict[str, ears.Heard] = {}  # what a caller said about themselves, while we ask about a neighbour
        self.voices: dict[str, float] = {}  # callers who are speaking right now, since when
        self.missed: dict[str, list[dict]] = {}  # what they talked over. Said after all if it was only a noise
        self.half: dict[str, tuple[str, float]] = {}   # words not answered yet, because the caller went on speaking
        self.about: dict[str, tuple[int, float]] = {}  # the neighbour a caller was asked about a moment ago
        self.first: dict[str, list[str]] = {}  # an answer to say before the next line, by person

    # ---------- small helpers

    def spawn(self, work) -> None:
        task = asyncio.create_task(work)
        self.tasks.add(task)
        task.add_done_callback(self._ended)

    def _ended(self, task: asyncio.Task) -> None:
        self.tasks.discard(task)
        if not task.cancelled() and task.exception():
            log.error("A step failed: %r", task.exception())

    def later(self, person, seconds: float, do, *args) -> None:
        """Runs `do` unless something else has happened to this person before that."""
        turn = person.turn

        async def wait():
            await asyncio.sleep(seconds)
            if person.turn == turn:
                await do(*args)
        self.spawn(wait())

    def create(self) -> Drill:
        d = colony()
        self.drills[d.key] = d
        self.save(d)
        return d

    def save(self, d: Drill) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO drills VALUES (?, ?)", (d.key, d.model_dump_json()))

    async def delete(self, d: Drill) -> None:
        for person in (*d.homes, *d.volunteers):
            person.turn += 1
        self.drills.pop(d.key, None)
        with self.db:
            self.db.execute("DELETE FROM drills WHERE key = ?", (d.key,))
        await self.hub.close([d.key, *(p.token for p in (*d.homes, *d.volunteers)), *(h.family_token for h in d.homes)])

    def note(self, d: Drill, text: str, kind: str = "") -> None:
        d.log.append([round(time.time() - d.began), text, kind])

    async def show(self, d: Drill) -> None:
        self.save(d)
        await self.hub.state(d.key, officer_view(d))
        for h in d.homes:
            await self.hub.state(h.token, home_view(d, h))
            if h.family:
                await self.hub.state(h.family_token, family_view(d, h))
        for v in d.volunteers:
            await self.hub.state(v.token, volunteer_view(d, v))

    async def tell(self, d: Drill, person: Home | Volunteer, key: str, **parts) -> None:
        talk = isinstance(person, Home) and person.talk
        keys = [*self.first.pop(person.token, []), key]
        turn = person.turn
        own = self.reply.pop(person.token, [])
        spoken, plain = ([lines.line(k, code, talk, bool(own), **(parts if k == key else {})) for k in keys] for code in (person.lang, "en"))
        if own:
            question = [own.pop()] if own[-1].endswith("?") else []
            # A bare "yes" is understood from the question that was asked, so the AI may word only these two questions itself.
            topic = person.asking.split(":")[0]
            if topic not in ("", "need") and not (topic in ("self", "again") and question and re.search(r"safe|సేఫ్", question[0], re.I)):
                question = []
            own = [s for s in own if not s.endswith("?")]
            fixed = spoken
            if all(k in lines.OPEN or k.startswith("back:") for k in keys):  # its answer is enough, but the open question must be asked
                back = "back:" + person.asking.split(":")[0].removeprefix("again_")
                spoken = [*own, *(question or ([lines.line(back, person.lang)] if person.asking and back[5:] in lines.BACK and "wait" not in keys else []))] or fixed
                plain = []
            else:  # first its answer, then what the rules decided, word for word
                spoken, plain = [*(s for s in own[:2] if "?" not in s), *spoken], plain if not own else []
        text, english = " ".join(spoken), " ".join(plain)
        said = Said(who="Foresight", text=text, english=english or (text if person.lang == "en" else ""))
        d.said = said.model_copy(update={"who": f"Foresight to {person.name}"})
        if isinstance(person, Home):
            person.lines.append(said)
            if not said.english:
                self.spawn(self.translate(d, person, said))
        if person.armed:
            question = isinstance(person, Home) and bool(person.asking)
            chat = question or isinstance(person, Home) and all(k in lines.OPEN or k.startswith("back:") for k in keys)  # news about help is never dropped
            held = self.kept.get(person.token, set())
            sounds = [asyncio.create_task(self.sound("" if part in held else part, person.lang)) for part in spoken]  # each part is kept, so the next time it is instant
            for part, sound in zip(spoken, sounds):
                audio = await sound
                message = {"type": "say", "text": part, "lang": person.lang, "audio": audio, "question": question, "chat": chat, "more": part is not spoken[-1]}
                if chat and time.time() - self.voices.get(person.token, 0) < 12:
                    self.missed.setdefault(person.token, []).append(message)
                    continue
                if chat and person.turn != turn:
                    return  # they said something newer meanwhile, so this answer is old
                await self.hub.send(person.token, message)

    @staticmethod
    async def sound(text: str, lang: str) -> str:
        if not text or not voice.enabled():
            return ""
        try:
            return base64.b64encode(await voice.speak(text, lang)).decode()
        except ProviderError as error:
            log.warning("%s", error)  # the page reads the line with the phone's own voice
            return ""

    async def translate(self, d: Drill, h: Home, said: Said) -> None:
        """An easy answer was understood without the AI. The officer's English comes a moment later."""
        said.english = await ears.english(said.text)
        if said.english and h.words == said.text:
            h.words = said.english
        if said.english and self.drills.get(d.key) is d:
            await self.show(d)

    # ---------- the check

    async def start(self, d: Drill, gap: float = 0) -> None:
        """First a warning to every phone. After `gap` seconds, the calls."""
        if d.calls_at:  # the officer does not want to wait
            return await self.round(d)
        if d.began and not d.ended and not d.solo:
            return
        d.solo = False
        fresh = colony()
        for h, new in zip(d.homes, [*fresh.homes, *(Home(number=h.number, name=h.name) for h in d.homes[len(fresh.homes):])]):
            h.turn += 1
            for field in ("status", "need", "note", "asking", "tries", "unclear", "volunteer", "reason", "words", "final", "sheltered", "asked", "supplies"):
                setattr(h, field, getattr(new, field))
            h.lines, h.script, h.real = [], new.script, h.armed or bool(h.push)
        for v, new in zip(d.volunteers, fresh.volunteers):
            v.turn += 1
            v.x, v.y, v.state, v.home, v.refused = new.x, new.y, "free", 0, []
        d.log, d.said, d.ended, d.outage, d.began = [], None, 0, 0, time.time()
        if not gap:
            return await self.round(d)
        d.calls_at = mark = time.time() + gap
        self.note(d, f"Practice warning sent to {sum(h.line is not Line.NONE for h in d.homes)} phones. The calls start in {round(gap)} seconds.")
        for h in d.homes:
            if h.armed:
                await self.hub.send(h.token, {"type": "warning", "seconds": gap})
            if h.push:
                self.spawn(self.nudge(h, "Practice drill: cyclone tonight", f"Foresight will call you in {round(gap)} seconds. Not a government alert.", 1))
        await self.show(d)

        async def wait():
            await asyncio.sleep(gap)
            if d.calls_at == mark and self.drills.get(d.key) is d:
                await self.round(d)
        self.spawn(wait())

    async def round(self, d: Drill) -> None:
        d.calls_at = 0
        called = [h for h in d.homes if h.line is not Line.NONE]
        self.note(d, f"Check started. Alarm sent to {len(called)} phones for {len(d.homes)} homes.")
        for h in called:
            if h.status is Status.WAITING:
                await self.alarm(d, h)
        for h in d.homes:
            if h.line is Line.NONE:
                self.note(d, f"{h.name} has no phone. {d.home(h.neighbour).name} will be asked about them.")
        await self.show(d)

    async def alarm(self, d: Drill, h: Home) -> None:
        h.turn += 1
        h.status, h.changed, h.asking, h.over = Status.ALARM, time.time(), "self", False
        h.tries += 1
        if h.push:
            self.spawn(self.nudge(h, "Foresight is calling", "AI assistant, practice drill. Tap to answer."))
        if h.armed:
            await self.hub.send(h.token, {"type": "alarm"})
        if h.armed or h.real:  # also when the signal is gone: let it ring as long as any phone, it may come back
            self.later(h, self.RING_CLOSED if h.push else self.RING, self.no_answer, d, h)
        elif h.script and not self.unplugged(d, h):
            self.later(h, (1.5 + h.number * .7 + random.random()) * self.PACE, self.answered, d, h)
        else:
            self.later(h, 4 * self.PACE, self.no_answer, d, h)

    async def nudge(self, h: Home, title: str, text: str, times: int = 3) -> None:
        """Rings a phone whose page is closed. It rings again until somebody answers or the call ends."""
        turn = h.turn
        for again in range(times):
            if again:
                await asyncio.sleep(8)
            if h.turn != turn or not h.push:
                return
            if not await push.send(h.push, title, text, f"/call/{h.token}"):
                h.push = {}

    async def answered(self, d: Drill, h: Home) -> None:
        """The phone was picked up, or home mode picked up by itself."""
        if h.status is not Status.ALARM:
            return
        h.turn += 1
        h.status, h.changed = Status.ASKING, time.time()
        await self.show(d)
        await self.ask(d, h, "ask", name=h.name)
        await self.show(d)

    async def ask(self, d: Drill, h: Home, key: str, **parts) -> None:
        h.turn += 1
        turn = h.turn
        await self.tell(d, h, key, **parts)
        if h.turn != turn:
            return
        if h.armed or h.real:
            # Time to hear the whole line first, then time to answer.
            self.wait_for(d, h, len(h.lines[-1].text) * self.READ)
        elif h.script and not self.unplugged(d, h):
            words = h.script.get(h.asking.split(":")[0], h.script.get("self", ""))
            self.later(h, (2.5 + random.random() * 2) * self.PACE, self.hears, d, h, words)
        else:
            self.later(h, 5 * self.PACE, self.quiet, d, h)

    def wait_for(self, d: Drill, h: Home, extra: float = 0) -> None:
        self.later(h, self.REPLY + extra, self.quiet, d, h)

    def talking(self, d: Drill, h: Home) -> None:
        """They are speaking right now: do not count this as silence, and do not answer the words before."""
        self.voices[h.token] = time.time()
        if h.token in self.half and not h.asking and h.status is not Status.ALARM:
            h.turn += 1
            return self.later(h, self.BREATH * 4, self.hears, d, h, "", True)
        if h.asking and h.status not in (Status.ALARM, Status.MOVING):
            h.turn += 1
            if h.token in self.half:  # they had said something already. If this was only a noise, answer that
                return self.later(h, self.BREATH * 4, self.hears, d, h, "", True)
            self.wait_for(d, h, 20)

    async def noise(self, d: Drill, h: Home) -> None:
        """It was not a voice after all. Go on at once with what was being said."""
        self.voices.pop(h.token, None)
        for message in self.missed.pop(h.token, []):
            await self.hub.send(h.token, message)
        if h.token in self.half:
            await self.hears(d, h, "", True)

    async def back(self, d: Drill, h: Home) -> None:
        """A phone has joined, or its signal is back. Carry on exactly where it was, without waiting for the next try."""
        if d.calls_at:
            return await self.hub.send(h.token, {"type": "warning", "seconds": max(1, d.calls_at - time.time())})
        if not d.began or d.ended:
            return
        at_door = h.volunteer and d.volunteer(h.volunteer).state == "there"
        if h.status is Status.ALARM:
            h.turn += 1
            await self.hub.send(h.token, {"type": "alarm"})
            self.later(h, self.RING_CLOSED if h.push else self.RING, self.no_answer, d, h)
        elif h.status is Status.SILENT and not at_door:
            self.note(d, f"The phone of {h.name} has signal again. Calling now.")
            await self.ring_again(d, h)
        elif h.asking and h.lines and h.lines[-1].who == "Foresight":  # say the open question again
            text = h.lines[-1].text
            await self.hub.send(h.token, {"type": "say", "text": text, "lang": h.lang, "audio": await self.sound(text, h.lang), "question": True, "more": False})

    async def ring_again(self, d: Drill, h: Home) -> None:
        """Call one home now: a friend joined late, or somebody hung up."""
        if h.line is Line.NONE:
            return
        if not d.began:  # a friend tries one call. Only the officer starts a round.
            d.began, d.solo = time.time(), True
        if h.status is Status.ALARM and time.time() - h.changed < 5:
            return  # tapped twice: it rings already
        d.ended = 0
        self.release(d, h)
        self.half.pop(h.token, None)
        self.about.pop(h.token, None)
        if h.lines:
            d.past.append(h.lines)
        h.need, h.reason, h.words, h.final, h.sheltered, h.unclear, h.tries, h.lines, h.asked, h.waited = "", "", "", False, False, 0, 0, [], [], 0
        self.note(d, f"Calling {h.name}.")
        await self.alarm(d, h)
        await self.dispatch(d)
        await self.show(d)

    async def aside(self, d: Drill, h: Home, ask: str, text: str) -> None:
        """They asked something, or need a moment. Answer it, then go back to the question."""
        if ask == "repeat" and h.asking:
            return await self.ask(d, h, "back:" + h.asking.split(":")[0].removeprefix("again_"))
        if ask == "eta":
            v = d.volunteer(h.volunteer) if h.volunteer else None
            if v and v.state == "going":
                return await self.tell(d, h, "coming" if h.need in ("supplies", "medicine") else "rescue", who=v.name, vehicle=v.vehicle, minutes=v.minutes)
            ask = "finding" if h.need else "other"
        if ask == "other":
            self.note(d, f"{h.name} asks: “{text}”", "stay")
        if ask in ("repeat", ""):
            ask = "here"
        if not h.asking or ask == "wait":
            await self.tell(d, h, ask)
            return self.wait_for(d, h, 25) if h.asking and h.status is not Status.MOVING else None
        self.first[h.token] = [ask]
        await self.ask(d, h, "back:" + h.asking.split(":")[0].removeprefix("again_"))

    async def quiet(self, d: Drill, h: Home) -> None:
        """Somebody picked up and then said nothing."""
        if h.real and not h.armed and h.status is Status.ASKING:  # not silence: the call dropped
            self.note(d, f"The call with {h.name} dropped. Calling again.", "drop")
            h.tries = 0
            await self.alarm(d, h)
            return await self.show(d)
        if h.asking.startswith("neighbour"):
            return await self.neighbour_says(d, h, ears.Heard(status="unseen"))
        if h.asking == "which":
            return await self.next_home(d, h, ears.Heard(near="unsure"))
        if h.asking in ("food", "short"):  # they are safe, only this answer is missing
            await self.stock(d, h, ears.Heard())
            return await self.show(d)
        if h.asking == "need":  # they already said they need help
            return await self.needs(d, h, "other")
        if h.asking in ("move", "why", "again_move"):  # safe, but no answer about the shelter
            return await self.stays(d, h, h.reason or "other", h.words or "Did not say why")
        if h.asking == "reached":
            h.unclear += 1
            if h.unclear < 2:
                return await self.ask(d, h, "reached")
            self.note(d, f"{h.name} left for the shelter but has not confirmed reaching it.", "help")
            return await self.needs(d, h, "route")
        h.unclear += 1
        if h.unclear < 2:
            return await self.ask(d, h, "again", name=h.name)
        self.note(d, f"{h.name} picked up but said nothing. Treating it as an emergency.", "help")
        await self.needs(d, h, "silent")

    @staticmethod
    def unplugged(d: Drill, h: Home) -> bool:
        return d.cut and h.x > 45 and not h.armed

    async def no_answer(self, d: Drill, h: Home) -> None:
        if h.tries < self.CALLS:
            self.note(d, f"{h.name} did not answer call {h.tries} of {self.CALLS}. Calling again.")
            await self.alarm(d, h)
            return await self.show(d)
        h.turn += 1
        h.status, h.asking, h.changed = Status.SILENT, "", time.time()
        self.note(d, f"{h.name} did not answer {self.CALLS} calls. Something may be wrong.", "silent")
        phones = [x for x in d.homes if x.line is not Line.NONE]
        dead = [x for x in phones if x.status is Status.SILENT or x.status is Status.ALARM and x.tries >= self.CALLS]
        if not d.outage and len(dead) >= max(self.MANY, len(phones) / 3):
            d.outage = time.time()
            self.note(d, f"{len(dead)} phones went silent together, so the network may be down. Visiting the homes at most risk first.", "drop")
        await self.show(d)
        await self.ask_neighbour(d, h)

    async def ask_neighbour(self, d: Drill, h: Home) -> None:
        """Only the two neighbours this home named are asked. Nobody is guessed from the map."""
        for number in (h.neighbour, h.second):
            if not number or number in h.asked:
                continue
            near = d.home(number)
            if near.line is not Line.NONE and near.status in (Status.SAFE, Status.STAYING) and not near.asking and not self.unplugged(d, near):
                h.asked.append(number)
                near.asking = f"neighbour:{h.number}"
                h.note = f"Asking {near.name}, a neighbour they named"
                self.note(d, f"Asking {near.name}, the {'first' if number == h.neighbour else 'second'} neighbour {h.name} named.")
                await self.ask(d, near, "neighbour", other=h.name)
                return await self.show(d)
            busy = near.status in (Status.WAITING, Status.ALARM, Status.ASKING) or near.status is Status.HELP and near.asking or near.asking and near.status is not Status.MOVING
            if busy and near.line is not Line.NONE:
                h.waited += 1
                if h.waited < 8:
                    return self.later(h, 2 * self.PACE, self.ask_neighbour, d, h)
            h.waited = 0
            h.asked.append(number)  # they need help themselves, or cannot be reached
        h.note = "No neighbour can check"
        await self.needs(d, h, "door")

    async def report(self, d: Drill, v: Volunteer, number: int, name: str, people: int, need: str) -> None:
        """A volunteer met somebody in trouble: a home already marked safe, or one that nobody registered."""
        if number:
            h = d.home(number)
            self.note(d, f"{v.name} reports: {h.name} needs help{', although it was marked safe' if h.status is Status.SAFE else ''}.", "help")
        else:
            h = self.add(d, name=name, people=people, line=Line.NONE, source=f"Added by {v.name} on the road. Not registered before")
            self.note(d, f"{v.name} found a home that was not on the list: {name}.", "help")
        d.ended = 0
        await self.needs(d, h, need)

    async def network(self, d: Drill, cut: bool) -> None:
        """Practice: the tower in the east of the colony goes down, or comes back."""
        d.cut = cut
        if cut:
            self.note(d, "Practice: a phone tower went down.", "drop")
            for h in d.homes:
                if h.status in (Status.ALARM, Status.ASKING) and not h.armed and h.line is not Line.NONE and self.unplugged(d, h):
                    await self.alarm(d, h)
        else:
            d.outage = 0
            self.note(d, "The phones are working again. Calling the silent homes.")
            for h in d.homes:
                at_door = h.volunteer and d.volunteer(h.volunteer).state == "there"
                if h.line is not Line.NONE and h.status is Status.SILENT and not at_door:
                    await self.ring_again(d, h)
        await self.show(d)

    def register(self, d: Drill, name: str, lang: str, people: int, care: list[str], neighbours: list[int]) -> Home:
        """A friend adds their own home to this drill. It is deleted with the drill."""
        h = self.add(d, name=name, lang=lang, people=people, care=", ".join(CARE[c][0] for c in care),
                     extra=max((CARE[c][1] for c in care), default=0), neighbour=neighbours[0], second=neighbours[1],
                     source="Registered by themselves, for this drill")
        self.note(d, f"{name} registered their home and named {d.home(h.neighbour).name} and {d.home(h.second).name} as neighbours.")
        self.save(d)
        return h

    @staticmethod
    def add(d: Drill, **about) -> Home:
        spots = [(12, 80), (64, 58), (90, 40), (48, 26), (8, 38), (38, 90), (92, 88), (62, 48)]
        guests = [h for h in d.homes if h.guest]
        if len(guests) >= len(spots):
            raise ValueError("This drill has no more room. Pick one of the homes instead.")
        x, y = spots[len(guests)]
        h = Home(number=len(d.homes) + 1, x=x, y=y, guest=True, **about)
        d.homes.append(h)
        return h

    # ---------- what people say

    async def says(self, d: Drill, h: Home, text: str) -> None:
        """A key press or speech from a home."""
        if not d.began or d.ended or h.line is Line.NONE:
            return
        if h.status is Status.ALARM:
            h.status = Status.ASKING
        if h.status is Status.WAITING:
            return
        await self.hears(d, h, text)

    async def hears(self, d: Drill, h: Home, text: str, whole: bool = False) -> None:
        h.turn += 1
        self.voices.pop(h.token, None)
        self.missed.pop(h.token, None)
        key = text.strip() if text.strip() in ("1", "2", "3", "4", "5") else ""
        if h.talk:
            before, when = self.half.pop(h.token, ("", 0))
            if key:
                pass
            elif before and time.time() - when < 12:  # one sentence, cut in two by a short pause
                text = f"{before.rstrip(' .,…')} {text}" if before != text else text
            if not text.strip():
                return self.wait_for(d, h)
            if not key:
                self.half[h.token] = (text, time.time())
                if not whole and ears.unfinished(text):
                    log.info("WAITING for the rest of the sentence")
                    return self.later(h, self.BREATH, self.hears, d, h, "", True)
            number, when = self.about.get(h.token, (0, 0))
            if not key and not h.asking and time.time() - when < 25 and re.search(ears.THEY, text, re.I):
                h.asking = f"neighbour:{number}"  # they add something about the neighbour we just asked about
                self.about.pop(h.token)
        text = text.strip()
        turn, asking = h.turn, h.asking or "again"
        other = d.home(int(asking.split(":")[1])).name if ":" in asking else ""
        moving = asking in ("move", "why", "again_move", "reached")
        if h.status is Status.STAYING and not h.asking and key == "1":
            asking, moving = "move", True  # they changed their mind
        if key:
            heard = self.pressed(key, asking)
        elif h.talk:
            heard = await ears.talk(text, asking if h.asking or h.status in (Status.ASKING, Status.ALARM) else "", h.lang, self.call(d, h), other)
        elif asking in ("food", "short"):
            heard = (ears.food_by_rules if asking == "food" else ears.short_by_rules)(text)
        else:
            heard = await (ears.about_moving(text, asking) if moving else ears.understand(text, asking, other))
            heard.english = heard.english or SCRIPT.get(text, "")
        if h.turn != turn:
            return  # they spoke again meanwhile. Their words wait in `half` and are read together with the rest
        self.half.pop(h.token, None)
        if h.talk and not key and asking in ("self", "again") and h.unclear and re.search(ears.FAINT, text, re.I):
            heard = ears.Heard(status="safe")  # the second small "aa" after the same question: a yes
        if heard.near and asking != "which" and not self.about_others(d, h, text):
            heard.near = heard.near_need = ""  # nobody spoke of another home
            self.about.pop(h.token, None)
        said = Said(who=h.name, text=f"Pressed {key}" if key else text, english="" if key or h.lang == "en" else heard.english)
        said.meant = " ".join(f"{k}={v}" for k in ("status", "need", "near", "move", "reason", "lacks", "ask") if (v := getattr(heard, k)))
        h.lines.append(said)
        d.said = said
        log.info("UNDERSTOOD %s", said.meant or "nothing")
        self.reply[h.token] = [s for s in ears.vet(heard.reply, h.lang) if other or not any(  # it never names a neighbour the caller did not name
            n in s and n.lower() not in text.lower() for x in d.homes if x is not h for n in (x.name, lines.name(x.name, "te")))] if h.talk else []
        try:
            await self.act(d, h, text, key, heard, asking, other, moving)
        finally:
            self.reply.pop(h.token, None)

    @staticmethod
    def about_others(d: Drill, h: Home, text: str) -> bool:
        """Do their own words speak of another home, and of trouble there? A plain question about the neighbours is not trouble."""
        low = text.lower()
        named = any(n.lower() in low for x in d.homes if x is not h for n in (x.name.removesuffix(" family"), lines.name(x.name, "te")))
        asks = re.search(r"సంగతి|గురించి|ఎలా ఉన్నారు|what about|how (are|is|about)", low) and not ears.danger(text) and not ears.cries(text)
        return bool(named or re.search(ears.NEXT_DOOR + "|" + ears.THEY, text, re.I)) and not asks

    def call(self, d: Drill, h: Home) -> str:
        """What the AI may know while it talks to this home."""
        near = [lines.name(d.home(n).name, h.lang) if n else "none" for n in (h.neighbour, h.second)]
        v = d.volunteer(h.volunteer) if h.volunteer else None
        now = {Status.SAFE: "marked safe", Status.HELP: "help is being arranged", Status.MOVING: "going to the shelter", Status.STAYING: "chose to stay at home"}.get(h.status, "not known yet")
        said = "\n".join(f"{'You' if s.who == 'Foresight' else 'They'}: {s.text}" for s in h.lines[-7:])
        return (f"Caller: {lines.name(h.name, h.lang)}. First neighbour: {near[0]}. Second neighbour: {near[1]}. The caller is: {now}."
                f"{f' {v.name} is ' + ('with them' if v.state == 'there' else 'coming') + '.' if v and v.state in ('going', 'there') else ''}\nThe talk so far:\n{said}")

    async def next_home(self, d: Drill, h: Home, heard: ears.Heard) -> None:
        """This caller says a neighbour is in trouble. Help goes to that home, and the caller's own answer still counts."""
        words = h.lines[-1].text.lower() if h.lines and h.lines[-1].who == h.name else ""
        named = next((x for x in sorted(d.homes, key=lambda x: x.number not in (h.neighbour, h.second)) if x is not h
                      and any(n.lower() in words for n in (x.name, lines.name(x.name, "te")))), None)
        guess = heard.near  # a house counts only if they named it. The AI likes to pick one.
        if named:
            heard.near = {h.neighbour: "first", h.second: "second"}.get(named.number, "other")
        elif not re.search(r"\bfirst\b(?! aid)|\bsecond\b(?!s)|మొదటి|రెండో|రెండవ", words):
            heard.near = "unsure"
        if heard.near != guess:
            self.reply.pop(h.token, None)  # its words may name the wrong house
        heard.near_need = heard.near_need or heard.need or ears.danger(h.lines[-1].text if h.lines and h.lines[-1].who == h.name else "")
        if h.asking != "which":
            self.waiting[h.token] = heard
            if heard.near == "unsure" and h.neighbour and h.second:
                h.asking = "which"
                return await self.ask(d, h, "which", a=d.home(h.neighbour).name, b=d.home(h.second).name)
        mine = self.waiting.pop(h.token, heard)
        x = named or (d.home(h.second if heard.near == "second" else h.neighbour) if h.neighbour else None)
        h.asking = "self"
        if x:
            sure = "" if heard.near != "unsure" else " They were not sure which neighbour, so we check here first."
            self.note(d, f"{h.name} says {x.name}{' next door' if x.number in (h.neighbour, h.second) else ''} needs help.{sure}", "help")
            d.ended = 0
            await self.tell(d, h, "near", other=x.name)
            if x.status is not Status.HELP:
                await self.needs(d, x, heard.near_need or mine.near_need or "other")
        if h.status is Status.HELP or h.need:
            h.asking = ""
        elif h.status in (Status.SAFE, Status.STAYING, Status.MOVING):
            h.asking = "reached" if h.status is Status.MOVING else ""
        elif mine.status == "safe":
            await self.act(d, h, "", "", ears.Heard(status="safe"), "self", "", False)
        else:
            await self.ask(d, h, "back:self")
        await self.show(d)

    async def act(self, d: Drill, h: Home, text: str, key: str, heard: ears.Heard, asking: str, other: str, moving: bool) -> None:
        """What follows from an answer. Rules only, no AI."""
        said = h.lines[-1]
        if h.lang == "te" and not key and text and not said.english:
            self.spawn(self.translate(d, h, said))
        if h.talk and not key and text:
            v = d.volunteer(h.volunteer) if h.volunteer else None
            if v and v.state in ("going", "there") and not heard.need and ears.who_comes(text):
                self.reply.pop(h.token, None)
                await self.tell(d, h, "comer", who=v.name)
                return await self.show(d)
            if not other and (heard.near or h.asking == "which"):
                return await self.next_home(d, h, heard)
            settled = not h.asking or h.asking == "reached"
            if settled and re.match(ears.ACK, text, re.I) and not (h.asking and heard.move and h.lines[-2].text.endswith("?")):
                if re.search(r"thank|థాంక్", text, re.I) and h.status is Status.SAFE and not h.asking:
                    await self.tell(d, h, "bye")
                return await self.show(d)  # "okay", "thanks": no answer needed, and never a sign that they are safe
            if heard.ask and heard.status in ("unclear", "unseen") and not heard.move and not (other and heard.status == "unseen"):
                await self.aside(d, h, heard.ask, heard.english or text)
                return await self.show(d)
            if not h.asking and h.status in (Status.HELP, Status.SILENT) and heard.status == "safe":
                h.asking = "sure"  # help is on the way: do not cancel it on one loose word
                await self.ask(d, h, "sure")
                return await self.show(d)
            if not h.asking and (heard.status == "unclear" or heard.status == "safe" and h.status is Status.SAFE):
                await self.aside(d, h, "bye" if heard.status == "safe" else "here", text)
                return await self.show(d)
            if asking == "sure" and h.need and heard.status == "help":
                h.asking = ""
                await self.aside(d, h, "eta", text)
                return await self.show(d)
        if other:
            return await self.neighbour_says(d, h, heard)
        if asking in ("food", "short") and h.asking == asking:
            await self.stock(d, h, heard)
            return await self.show(d)
        if moving and heard.status != "help":
            await self.decides(d, h, asking, heard, (heard.english or text) if not key else "")
            return await self.show(d)
        if heard.status == "help":
            v = d.volunteer(h.volunteer) if h.volunteer else None
            if heard.need or asking == "need" or h.status is Status.HELP and v and v.state in ("offered", "going"):
                await self.needs(d, h, heard.need or "other")
            else:
                h.asking, h.status = "need", Status.HELP
                h.changed = time.time()
                self.reply.pop(h.token, None)  # the ready line says at once that help is being arranged
                await self.ask(d, h, "need")
        elif heard.status == "safe" and heard.doubt:
            h.asking = "sure"
            self.note(d, f"{h.name} said safe, but also a danger word. Asking once more.")
            await self.ask(d, h, "sure")
        elif heard.status == "safe" and h.low and h.status in (Status.ASKING, Status.ALARM):
            h.asking = "move"
            self.note(d, f"{h.name} is fine, but the sea can reach the house. Asking them to move.")
            await self.ask(d, h, "move")
            await self.next_door(d, h)
        elif heard.status == "safe":
            h.unclear = 0
            await self.said_safe(d, h)
        elif asking == "need":
            h.unclear += 1
            if h.talk and h.unclear < 2:
                await self.ask(d, h, "need")
            else:
                await self.needs(d, h, "other")
        elif h.status in (Status.ASKING, Status.ALARM):
            h.unclear += 1
            if h.unclear > 2:
                self.note(d, f"{h.name} could not be understood. Sending somebody to be sure.")
                await self.needs(d, h, "door")
            else:
                await self.ask(d, h, "unclear")
        await self.show(d)

    @staticmethod
    def pressed(key: str, asking: str) -> ears.Heard:
        if asking == "which":
            return ears.Heard(near="second" if key == "2" else "first")
        if asking == "need":
            return ears.Heard(status="help", need={"1": "breathing", "2": "water", "3": "walk"}.get(key, "other"))
        if asking == "food":
            return ears.Heard(lacks={"1": "none", "2": "some"}.get(key, ""))
        if asking == "short":
            return ears.Heard(lacks={"1": "food", "2": "water", "3": "medicine"}.get(key, ""))
        if asking in ("move", "again_move"):
            return ears.Heard(move={"1": "yes", "2": "no"}.get(key, ""))
        if asking == "why":
            return ears.Heard(move="no", reason={"1": "animals", "2": "theft", "3": "elder", "4": "ride"}.get(key, "other"))
        if asking == "reached":
            return ears.Heard(move="yes") if key == "1" else ears.Heard(status="help")
        return ears.Heard(status={"1": "safe", "2": "help", "3": "unseen"}.get(key, "unclear"))

    # ---------- going to the shelter, or not

    async def decides(self, d: Drill, h: Home, asking: str, heard: ears.Heard, words: str) -> None:
        """Yes, no, or why not. Nobody is pushed: a "no" is asked about once, and passed on word for word."""
        if asking == "reached":
            if heard.move == "yes":
                h.sheltered = True
                return await self.safe(d, h, f"{h.name} reached the shelter.", "at_shelter")
            return await self.ask(d, h, "reached")
        if heard.move == "yes":
            h.status, h.asking, h.changed, h.unclear = Status.MOVING, "reached", time.time(), 0
            h.reason, h.final, h.note = "", False, "On the way to the shelter"
            self.release(d, h)
            self.note(d, f"{h.name} agreed to go to the shelter.")
            h.turn += 1
            turn = h.turn
            await self.tell(d, h, "go_now")
            if h.turn == turn:
                if h.script and not h.armed and not h.real:
                    self.later(h, (9 + random.random() * 6) * self.PACE, self.hears, d, h, h.script.get("reached", "1"))
                else:
                    self.later(h, self.WALK, self.ask, d, h, "reached")
            return
        if heard.move == "no" and asking == "again_move":
            h.final = True
            return await self.stays(d, h, h.reason, h.words, "stay_final")
        if heard.reason in ("elder", "ride"):  # this we can solve: send a vehicle
            self.note(d, f"{h.name} would go, but: {REASONS[heard.reason].lower()}. Sending a vehicle.")
            return await self.needs(d, h, "walk" if heard.reason == "elder" else "ride")
        if heard.reason or asking == "why" and (heard.move == "no" or words):
            return await self.stays(d, h, heard.reason or "other", words or REASONS[heard.reason or "other"])
        if heard.move == "no":
            h.asking = "why"
            return await self.ask(d, h, "why")
        h.unclear += 1
        if h.unclear > 2:
            return await self.stays(d, h, "other", "Could not be understood")
        await self.ask(d, h, asking if asking != "again_move" else "move")

    async def stays(self, d: Drill, h: Home, reason: str, words: str, line: str = "stay") -> None:
        h.turn += 1
        h.status, h.asking, h.reason, h.words, h.changed = Status.STAYING, "", reason, words, time.time()
        h.note = "Staying after your answer" if h.final else "Waiting for your answer"
        self.note(d, f"{h.name} is staying{' after hearing the answer' if h.final else ''}: “{words}”", "stay")
        await self.tell(d, h, line)
        await self.finish(d)
        await self.show(d)

    async def answer(self, d: Drill, reason: str, te: str, en: str) -> int:
        """The officer's answer goes to every home that gave this reason. Only the officer can promise anything."""
        homes = [h for h in d.homes if h.status is Status.STAYING and h.reason == reason and not h.asking and not h.final]
        if homes:
            self.note(d, f"The officer answered {len(homes)} {'home' if len(homes) == 1 else 'homes'}: {en}")
        for h in homes:
            h.asking, h.final, h.note = "again_move", False, "Telling them your answer"
        for h in homes:
            await self.ask(d, h, "answer", answer={"te": te, "en": en})
        await self.show(d)
        return len(homes)

    async def safe(self, d: Drill, h: Home, why: str, line: str = "safe") -> None:
        h.turn += 1
        h.status, h.need, h.asking, h.reason, h.note, h.changed = Status.SAFE, "", "", "", why, time.time()
        self.note(d, why, "safe")
        self.release(d, h)
        if line:
            await self.tell(d, h, line)
            h.over = True
        await self.next_door(d, h)
        await self.finish(d)

    async def said_safe(self, d: Drill, h: Home) -> None:
        """Safe now. Before the call ends: can they get through the night?"""
        why = f"{h.name} said they are safe."
        if h.supplies or not (h.armed or h.real or "food" in h.script):
            return await self.safe(d, h, why)
        h.turn += 1
        h.status, h.need, h.reason, h.note, h.changed, h.unclear = Status.SAFE, "", "", why, time.time(), 0
        h.asking = "food"
        self.note(d, why, "safe")
        self.release(d, h)
        await self.ask(d, h, "food")

    async def stock(self, d: Drill, h: Home, heard: ears.Heard) -> None:
        """The answer about rice, water and medicine. What is short is a real job for a volunteer."""
        if heard.status == "help":
            if heard.need:
                return await self.needs(d, h, heard.need)
            h.asking, h.status, h.changed = "need", Status.HELP, time.time()
            return await self.ask(d, h, "need")
        if heard.lacks == "some" and h.asking == "food":
            h.asking = "short"
            return await self.ask(d, h, "short")
        if not heard.lacks:
            h.unclear += 1
            if h.unclear < 2:
                return await self.ask(d, h, "back:" + h.asking)
        if heard.lacks in ("", "some"):
            h.supplies = "Something is short, not clear what" if h.asking == "short" else "Not clear if they have enough"
        elif heard.lacks == "none":
            h.supplies = "Enough for tonight"
        else:
            h.supplies = "Short of " + " and ".join({"food": "rice", "water": "drinking water", "medicine": "medicines"}[k] for k in heard.lacks.split())
        self.note(d, f"{h.name}: {h.supplies[0].lower()}{h.supplies[1:]}.", "help" if h.supplies.startswith(("Short", "Something")) else "safe")
        if h.supplies.startswith(("Short", "Something")):
            return await self.needs(d, h, "medicine" if "medicine" in heard.lacks else "supplies")
        h.asking = ""
        h.turn += 1
        await self.tell(d, h, "safe")
        h.over = True
        await self.next_door(d, h)
        await self.finish(d)

    async def next_door(self, d: Drill, h: Home) -> None:
        """Homes without a phone: this neighbour is their only voice, whatever happened to the neighbour."""
        for x in d.homes:
            if x.line is Line.NONE and x.neighbour == h.number and x.status is Status.WAITING:
                x.status, x.changed = Status.ASKING, time.time()
                await self.ask_neighbour(d, x)

    async def neighbour_says(self, d: Drill, near: Home, heard: ears.Heard) -> None:
        h = d.home(int(near.asking.split(":")[1]))
        near.asking = ""
        near.turn += 1
        self.about[near.token] = (h.number, time.time())
        await self.tell(d, near, "neighbour_thanks")
        if h.status not in (Status.SAFE, Status.HELP) or h.need == "door" and heard.status in ("safe", "help"):
            if heard.status == "safe" and not heard.doubt:
                await self.safe(d, h, f"{near.name} next door says {h.name} is safe.", "")
            elif heard.status == "help":
                self.note(d, f"{near.name} says {h.name} needs help.", "help")
                await self.needs(d, h, heard.need or "other")
            else:
                self.note(d, f"{near.name} has not seen {h.name}.", "silent")
                await self.ask_neighbour(d, h)
        await self.show(d)

    # ---------- help

    async def close(self, d: Drill, h: Home) -> None:
        """The last words to somebody in trouble. Then the call ends by itself, so it costs nothing and the phone stays free."""
        if h.talk and h.armed and not h.over:
            await self.tell(d, h, "calm")
            h.over = True

    async def needs(self, d: Drill, h: Home, need: str) -> None:
        v = d.volunteer(h.volunteer) if h.volunteer else None
        if v and v.state in ("offered", "going") and h.status is Status.HELP and need in (h.need, "other"):
            h.asking = ""  # said again: the same help stays on its way
            await self.aside(d, h, "eta", "")
            return await self.show(d)
        h.turn += 1
        h.need, h.asking, h.over, h.changed = need, "", False, time.time()
        h.status = Status.SILENT if need == "door" else Status.HELP
        why = f" {h.care}." if h.extra and h.care else ""
        self.note(d, f"{h.name}: {NEEDS[need][1].lower()}. Urgency {h.urgency} of 100.{why}", "help" if need != "door" else "silent")
        self.release(d, h)
        if need not in ("door", "silent"):
            await self.tell(d, h, "help", need=need)
        await self.dispatch(d)
        await self.next_door(d, h)
        await self.show(d)

    def release(self, d: Drill, h: Home) -> None:
        if h.volunteer:
            v = d.volunteer(h.volunteer)
            if v.home == h.number:
                v.turn += 1
                v.state, v.home = "free", 0
            h.volunteer = 0

    @staticmethod
    def fits(v: Volunteer, h: Home) -> bool:
        """The vehicle can do this job. A bike can look and carry medicine, but not move a family."""
        return v.vehicle in NEEDS[h.need][2] and not (v.vehicle == "bike" and h.need == "other" and h.people > 2)

    @staticmethod
    def minutes(v: Volunteer, h: Home) -> int:
        return max(2, round(math.dist((v.x, v.y), (h.x, h.y)) / SPEED[v.vehicle] + 1))

    async def dispatch(self, d: Drill) -> None:
        """The most urgent home first, then the nearest volunteer who can do it."""
        for h in sorted((h for h in d.homes if h.need and not h.volunteer), key=lambda h: (-h.urgency, h.changed)):
            can = [v for v in d.volunteers if v.state == "free" and self.fits(v, h) and h.number not in v.refused]
            if not can and (v := self.borrow(d, h)):
                other = d.home(v.home)
                if v.state == "going":
                    OLD[d.key, other.number] = v.name
                other.volunteer, other.note = 0, "Finding another volunteer"
                v.turn += 1
                v.state, v.home = "free", 0
                self.note(d, f"{h.name} is more urgent than {other.name}, so {v.name} is asked to go there instead.", "drop")
                await self.offer(d, v, h)
                return await self.dispatch(d)  # and now somebody for the other home
            if not can:
                if h.note != "Waiting for a volunteer":
                    h.note = "Waiting for a volunteer"
                    self.note(d, f"No free volunteer can reach {h.name} yet. The officer should call the control room.", "help")
                    if h.need not in ("door", "silent"):
                        await self.close(d, h)
                continue
            await self.offer(d, min(can, key=lambda v: self.minutes(v, h)), h)

    async def offer(self, d: Drill, v: Volunteer, h: Home) -> None:
        v.turn += 1
        v.state, v.home, v.minutes, h.volunteer = "offered", h.number, self.minutes(v, h), v.number
        h.note = f"Asking {v.name}"
        self.note(d, f"Asking {v.name} ({v.vehicle}, {v.minutes} min) to go to {h.name}.")
        if v.armed:
            await self.hub.send(v.token, {"type": "alarm"})
            self.later(v, self.RING * 1.5, self.drops, d, v, "did not answer")
            await self.tell(d, v, "offer", who=v.name, home=h.name, need=h.need, minutes=v.minutes)
        else:
            self.later(v, (2 + random.random() * 2) * self.PACE, self.accepts, d, v)

    def borrow(self, d: Drill, h: Home) -> Volunteer | None:
        """Nobody is free: take the volunteer of a clearly less urgent home, best of all one somebody else can cover."""
        able = [v for v in d.volunteers if v.state in ("offered", "going") and self.fits(v, h)
                and h.number not in v.refused and d.home(v.home).urgency <= h.urgency - 10]

        def cost(v: Volunteer):
            other = d.home(v.home)
            covered = any(f.state == "free" and self.fits(f, other) and other.number not in f.refused for f in d.volunteers)
            return not covered, other.urgency, self.minutes(v, h)
        return min(able, key=cost, default=None)

    async def accepts(self, d: Drill, v: Volunteer) -> None:
        if v.state != "offered":
            return
        h = d.home(v.home)
        v.turn += 1
        v.state = "going"
        h.note = f"{v.name} is on the way"
        old = OLD.pop((d.key, h.number), "")
        self.note(d, f"{v.name} is going to {h.name}, about {v.minutes} minutes.")
        if v.armed:
            await self.tell(d, v, "go")
        if h.need != "door":
            if old:
                await self.tell(d, h, "changed", old=old, who=v.name, vehicle=v.vehicle, minutes=v.minutes)
            else:
                await self.tell(d, h, "coming" if h.need in ("supplies", "medicine") else "rescue", who=v.name, vehicle=v.vehicle, minutes=v.minutes)
            await self.close(d, h)
        if not v.armed:
            self.later(v, (24 + v.minutes * 2) * self.PACE, self.reaches, d, v)
        await self.show(d)

    async def drops(self, d: Drill, v: Volunteer, why: str = "can't make it") -> None:
        """A volunteer said no, went silent or broke down. Find another one straight away."""
        if v.state not in ("offered", "going"):
            return
        h, was = d.home(v.home), v.state
        v.turn += 1
        v.refused.append(h.number)
        v.state, v.home, h.volunteer = "out" if was == "going" else "free", 0, 0
        if was == "going":
            OLD[d.key, h.number] = v.name
        self.note(d, f"{v.name} {why}. Finding somebody else for {h.name}.", "drop")
        h.note = "Finding another volunteer"
        await self.show(d)
        await self.dispatch(d)
        await self.show(d)

    async def reaches(self, d: Drill, v: Volunteer) -> None:
        if v.state != "going":
            return
        h = d.home(v.home)
        v.turn += 1
        v.state, v.x, v.y = "there", h.x, h.y
        h.note = f"{v.name} is with them"
        self.note(d, f"{v.name} reached {h.name}.")
        await self.tell(d, h, "arrived", who=v.name)
        if not v.armed:
            self.later(v, 7 * self.PACE, self.done, d, v)
        await self.show(d)

    async def done(self, d: Drill, v: Volunteer) -> None:
        if v.state != "there":
            return
        h = d.home(v.home)
        h.sheltered = h.need in TO_SHELTER
        if h.supplies.startswith("Short") and h.need in ("supplies", "medicine"):
            h.supplies = f"{v.name} took care of it: {h.supplies[0].lower()}{h.supplies[1:]}"
        await self.safe(d, h, f"{v.name} brought {h.name} to the shelter." if h.sheltered
                        else f"{v.name} confirmed at the door: {h.name} is safe.", "")
        await self.dispatch(d)
        await self.show(d)

    async def officer_sets(self, d: Drill, h: Home, status: str) -> None:
        if not d.began:
            return
        if status == "safe":
            await self.safe(d, h, f"The officer marked {h.name} safe.", "")
            await self.dispatch(d)
        else:
            d.ended = 0
            self.note(d, f"The officer marked {h.name} as needing help.", "help")
            await self.needs(d, h, "other")
        await self.show(d)

    async def practice_drop(self, d: Drill) -> bool:
        going = [v for v in d.volunteers if v.state == "going"]
        if not going:
            return False
        await self.drops(d, max(going, key=lambda v: d.home(v.home).urgency), "has a puncture")
        return True

    async def finish(self, d: Drill) -> None:
        if not d.ended and not d.solo and all(h.status is Status.SAFE and h.asking not in ("food", "short") or h.status is Status.STAYING and h.final for h in d.homes):
            d.ended = time.time()
            took = round(d.ended - d.began)
            staying = [h.name for h in d.homes if h.status is Status.STAYING]
            if staying:
                self.note(d, f"Everybody has answered. {', '.join(staying)} chose to stay. All others are confirmed safe.", "stay")
                return
            self.note(d, f"Every home is confirmed safe: {sum(h.people for h in d.homes)} people. Drill time {took // 60}:{took % 60:02}.", "safe")


OLD: dict[tuple[str, int], str] = {}  # who was coming before, so the home hears one clear change


# ---------- what each screen may see

def officer_view(d: Drill) -> dict:
    return {
        "place": d.place, "join": d.join, "began": 0 if d.solo else d.began, "calls_in": max(0, d.calls_at - time.time()) if d.calls_at else 0, "ended": d.ended, "now": time.time(), "voice": sarvam.enabled(), "speaks": voice.enabled(),
        "cut": d.cut, "outage": d.outage, "calls": Engine.CALLS, "answers": {k: [en for _, en in v] for k, v in lines.ANSWERS.items()}, "reasons": REASONS,
        "homes": [{**h.model_dump(include={"number", "token", "name", "lang", "line", "people", "care", "x", "y", "status", "need",
                                           "note", "armed", "player", "volunteer", "neighbour", "second", "asked", "tries", "source", "guest", "reason", "words", "final", "low", "family", "family_token", "sheltered", "supplies"}),
                   "urgency": h.urgency, "what": NEEDS[h.need][1] if h.need else "",
                   "lines": [s.model_dump() for s in h.lines[-8:]]} for h in d.homes],
        "volunteers": [v.model_dump(include={"number", "token", "name", "vehicle", "x", "y", "state", "home", "minutes", "armed"})
                       for v in d.volunteers],
        "areas": areas(d), "log": d.log[-60:], "said": d.said and d.said.model_dump()}


def home_view(d: Drill, h: Home) -> dict:
    v = d.volunteer(h.volunteer) if h.volunteer else None
    return {"name": h.name, "lang": h.lang, "line": h.line, "status": h.status, "asking": h.asking, "over": h.over and not h.asking, "place": d.place,
            "began": bool(d.began), "calls_in": max(0, d.calls_at - time.time()) if d.calls_at else 0, "voice": sarvam.enabled(), "family": h.family.split(",")[0], "talk": h.talk, "changed": h.changed, "last": h.lines[-1].model_dump() if h.lines else None,
            "coming": {"name": v.name, "vehicle": v.vehicle, "minutes": v.minutes, "state": v.state}
            if v and v.state in ("going", "there") else None}


def volunteer_view(d: Drill, v: Volunteer) -> dict:
    h = d.home(v.home) if v.home else None
    return {"name": v.name, "vehicle": v.vehicle, "state": v.state, "minutes": v.minutes, "place": d.place, "voice": sarvam.enabled(),
            "began": bool(d.began), "homes": [[x.number, x.name] for x in d.homes],
            "home": {"number": h.number, "name": h.name, "people": h.people, "what": NEEDS[h.need][1] if h.need else "", "shelter": h.need in TO_SHELTER,
                     "urgency": h.urgency} if h else None}


def family_view(d: Drill, h: Home) -> dict:
    """For the one relative they chose. Where things stand, never health details."""
    v = d.volunteer(h.volunteer) if h.volunteer else None
    return {"name": h.name, "who": h.family.split(",")[0], "status": h.status, "changed": h.changed, "began": bool(d.began), "place": d.place, "sheltered": h.sheltered,
            "by": h.note if h.status is Status.SAFE else "",
            "coming": {"name": v.name, "vehicle": v.vehicle, "state": v.state, "minutes": v.minutes} if v and v.state in ("going", "there") else None}
