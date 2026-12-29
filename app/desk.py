"""The officer asks out loud, "Who is still stuck?", and hears an answer. The AI only picks which question it was.
The answer is built here from the live list, so it cannot be made up."""

import re

from app import lines, sarvam
from app.world import NEEDS, REASONS, Drill, Home, Status, areas

TOPICS = {
    "areas": r"\b(area|zone|lane|street|road|colou?r)s?\b|affected|worst hit|ఏరియా|ప్రాంత|వీధి",
    "staying": r"refus|not leav|won'?t (leave|go|come)|staying|stay back|not coming|why|వెళ్ళట్లే|వెళ్లట్లే|రావట్లే|రాను అ|ఎందుకు|vellatle|ravatle|enduku",
    "silent": r"not (been )?(reach|answer)|no answer|unreach|missing|silent|సమాధానం|ఎత్తలే|దొరకలే|samadhanam",
    "moving": r"on the way|moving|left home|walking|shelter|దారిలో|షెల్టర్|బయల్దేర|daarilo",
    "volunteers": r"volunteer|vehicle|driver|free|వాలంటీర్|బండి|ఖాళీ|khali",
    "help": r"stuck|help|urgent|danger|first|worst|trouble|need|సహాయం|ఇరుక్కు|ప్రమాదం|ముందు|అత్యవసర|sahayam|chikku",
}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["topic", "home"],
          "properties": {"topic": {"type": "string", "enum": [*TOPICS, "person", "summary"]}, "home": {"type": "integer"}}}
REASON_TE = {"animals": "పశువుల కోసం", "theft": "దొంగల భయంతో", "other": "వేరే కారణంతో"}


def person(d: Drill, text: str) -> Home | None:
    low = text.lower()
    return next((h for h in d.homes if h.name.lower().removesuffix(" family") in low or lines.NAMES.get(h.name, h.name) in text), None)


async def answer(d: Drill, question: str) -> tuple[str, str, str]:
    """Returns the answer in the language of the question, the same in English, and the language."""
    lang = "te" if re.search(r"[\u0c00-\u0c7f]", question) else "en"
    home = person(d, question)
    topic = "person" if home else next((t for t, words in TOPICS.items() if re.search(words, question, re.I)), "")
    if not topic and sarvam.enabled():
        names = ", ".join(f"{h.number} {h.name}" for h in d.homes)
        try:
            data = await sarvam.think(
                "An officer running a cyclone check asks a question in Telugu or English. Pick its topic. help = who needs help or is in "
                "danger. silent = who has not answered. staying = who refuses to leave and why. moving = who is on the way to the "
                "shelter. volunteers = who is free or busy. areas = which part of the colony is worst or how each part is. person = about one home, give its number. summary = anything else. "
                f"home = 0 unless person. Homes: {names}", f"<<<{question}>>>", SCHEMA)
            topic = data.get("topic", "")
            if topic == "person" and 1 <= data.get("home", 0) <= len(d.homes):
                home = d.home(data["home"])
        except sarvam.ProviderError:
            pass
    make = lambda code: about(d, home, code) if topic == "person" and home else TELL.get(topic, summary)(d, code)
    return make(lang), make("en"), lang


def names(homes, lang: str) -> str:
    return ", ".join(lines.name(h.name, "te") if lang == "te" else h.name for h in homes)


def about(d: Drill, h: Home, lang: str) -> str:
    v = d.volunteer(h.volunteer) if h.volunteer else None
    who = lines.name(h.name, "te") if lang == "te" else h.name
    if lang == "te":
        if h.need:
            return f"{who} కి సహాయం కావాలి: {lines.NEED_TE.get(h.need, 'ఇంటికి వెళ్ళి చూడాలి')}. " + (
                f"{lines.name(v.name, 'te')} వెళ్తున్నారు." if v else "ఇంకా ఎవరూ దొరకలేదు.")
        return {Status.SAFE: f"{who} క్షేమం.", Status.MOVING: f"{who} షెల్టర్ కి వెళ్తున్నారు.", Status.STAYING: f"{who} {REASON_TE.get(h.reason, '')} ఇంట్లోనే ఉన్నారు.",
                Status.SILENT: f"{who} నుంచి సమాధానం లేదు."}.get(h.status, f"{who} తో ఇంకా మాట్లాడుతున్నాం.")
    if h.need:
        return f"{who}: {NEEDS[h.need][1].lower()}, urgency {h.urgency} of 100. " + (
            f"{v.name} is {'there' if v.state == 'there' else 'being asked' if v.state == 'offered' else f'on the way, about {v.minutes} minutes'}." if v else "No volunteer yet.")
    return {Status.SAFE: f"{who} is safe. {h.note}", Status.MOVING: f"{who} is on the way to the shelter and has not confirmed reaching it.",
            Status.STAYING: f"{who} is staying at home. They said: {h.words}", Status.SILENT: f"{who} has not answered. {h.note}."}.get(
        h.status, f"{who} has not finished talking to me yet.")


def help_(d: Drill, lang: str) -> str:
    homes = sorted((h for h in d.homes if h.need), key=lambda h: -h.urgency)
    if not homes:
        return "ఇప్పుడు ఎవరికీ సహాయం అవసరం లేదు." if lang == "te" else "Nobody needs help right now."
    alone = [h for h in homes if not h.volunteer]
    if lang == "te":
        return f"{len(homes)} ఇళ్ళకి సహాయం కావాలి. ముందు {about(d, homes[0], lang)}" + (f" తర్వాత {names(homes[1:], lang)}." if homes[1:] else "")
    text = f"{len(homes)} {'home needs' if len(homes) == 1 else 'homes need'} help. Most urgent is {about(d, homes[0], lang)}"
    if homes[1:]:
        text += f" Then {names(homes[1:], lang)}."
    return text + (f" Nobody is going yet to {names(alone, lang)}." if alone else "")


def silent(d: Drill, lang: str) -> str:
    homes = [h for h in d.homes if h.status in (Status.WAITING, Status.ALARM, Status.ASKING, Status.SILENT)]
    if not homes:
        return "అందరూ సమాధానం ఇచ్చారు." if lang == "te" else "Every home has been reached."
    return f"{len(homes)} ఇళ్ళ నుంచి ఇంకా సమాధానం లేదు: {names(homes, lang)}." if lang == "te" else f"{len(homes)} not reached yet: {names(homes, lang)}."


def staying(d: Drill, lang: str) -> str:
    groups = {r: [h for h in d.homes if h.status is Status.STAYING and h.reason == r] for r in REASONS}
    groups = {r: hs for r, hs in groups.items() if hs}
    if not groups:
        return "రాను అన్నవాళ్ళు ఎవరూ లేరు." if lang == "te" else "Nobody is refusing to leave."
    if lang == "te":
        return " ".join(f"{names(hs, lang)} {REASON_TE.get(r, '')} రావట్లేదు." for r, hs in groups.items())
    return " ".join(f"{REASONS[r]}: {names(hs, lang)}." for r, hs in groups.items())


def moving(d: Drill, lang: str) -> str:
    homes = [h for h in d.homes if h.status is Status.MOVING]
    if not homes:
        return "ఇప్పుడు దారిలో ఎవరూ లేరు." if lang == "te" else "Nobody is on the way right now."
    return f"{names(homes, lang)} షెల్టర్ కి వెళ్తున్నారు." if lang == "te" else f"On the way to the shelter: {names(homes, lang)}."


def volunteers(d: Drill, lang: str) -> str:
    free = [v for v in d.volunteers if v.state == "free"]
    if lang == "te":
        return f"{len(free)} వాలంటీర్లు ఖాళీగా ఉన్నారు: {names(free, lang)}." if free else "ఖాళీగా ఎవరూ లేరు."
    return "Free now: " + ", ".join(f"{v.name} with {'an' if v.vehicle == 'auto' else 'a'} {v.vehicle}" for v in free) + "." if free else "No volunteer is free."


AREA_TE = {"west": "వెస్ట్ లేన్", "school": "స్కూల్ రోడ్డు", "market": "మార్కెట్ వీధి", "east": "ఈస్ట్ లేన్"}


def parts(d: Drill, lang: str) -> str:
    found = areas(d)
    if not found[0]["level"]:
        return summary(d, lang)
    worst = next((a for a in found if a["worst"]), None)
    by = {c: [AREA_TE[a["id"]] if lang == "te" else a["name"] for a in found if a["level"] == c] for c in ("red", "orange", "green")}
    if lang == "te":
        return (f"ఎక్కువ ప్రమాదం {AREA_TE[worst['id']]} లో ఉంది. " if worst else "") + " ".join(
            f"{t}: {', '.join(by[c])}." for c, t in (("red", "రెడ్"), ("orange", "ఆరెంజ్"), ("green", "గ్రీన్")) if by[c])
    return (f"{worst['name']} is worst hit: {worst['why']}. " if worst else "") + " ".join(f"{c.title()}: {', '.join(by[c])}." for c in by if by[c])


def summary(d: Drill, lang: str) -> str:
    safe = sum(h.status is Status.SAFE for h in d.homes)
    if not d.began:
        return "డ్రిల్ ఇంకా మొదలవలేదు." if lang == "te" else "The check has not started yet."
    return (f"{len(d.homes)} ఇళ్ళలో {safe} క్షేమం. {help_(d, lang)}" if lang == "te"
            else f"{safe} of {len(d.homes)} homes are safe. {help_(d, lang)} {staying(d, lang)}")


TELL = {"areas": parts, "help": help_, "silent": silent, "staying": staying, "moving": moving, "volunteers": volunteers, "summary": summary}
