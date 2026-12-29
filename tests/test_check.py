import asyncio

import pytest

from app import desk, ears, lines
from app.engine import Engine, family_view, home_view, volunteer_view
from app.hub import Hub
from app.world import Status


@pytest.fixture
def engine(tmp_path):
    e = Engine(str(tmp_path / "t.db"), Hub())
    e.PACE, e.RING, e.REPLY, e.READ = .01, .05, .05, 0
    return e


async def until(test, seconds=4):
    for _ in range(int(seconds * 100)):
        if test():
            return
        await asyncio.sleep(.01)
    raise AssertionError("did not happen")


async def test_whole_drill_ends_with_everyone_safe(engine):
    d = engine.create()
    await engine.start(d)
    staying = lambda: [h.name for h in d.homes if h.status is Status.STAYING]
    await until(lambda: len(staying()) == 3 and all(h.status in (Status.SAFE, Status.STAYING) for h in d.homes))
    assert not d.ended and staying() == ["Salim", "Ganga", "Prasad"]
    assert await engine.answer(d, "animals", "షెడ్ ఉంది.", "There is a shed.") == 1
    assert await engine.answer(d, "theft", "పోలీసులు ఉంటారు.", "Police will patrol.") == 2  # one answer, two homes
    await until(lambda: d.ended)
    log = " | ".join(text for _, text, _ in d.log)
    assert "Asking Appa Rao, the first neighbour Nookaraju family named" in log and "water in the house" in log
    assert "Yesu Babu did not answer 3 calls" in log and "has not seen Yesu Babu" in log
    assert all(h.status is Status.SAFE for h in d.homes)
    assert all(v.state == "free" for v in d.volunteers)


async def test_volunteer_dropout_is_replaced_and_home_is_told(engine):
    d = engine.create()
    engine.PACE = .02
    await engine.start(d)
    lakshmi = d.home(1)
    await until(lambda: lakshmi.volunteer and d.volunteer(lakshmi.volunteer).state == "going")
    first = d.volunteer(lakshmi.volunteer)
    await engine.drops(d, first)
    await until(lambda: lakshmi.volunteer and d.volunteer(lakshmi.volunteer).state == "going")
    assert lakshmi.volunteer != first.number and first.state == "out"
    assert f"{first.name} can't make it" in lakshmi.lines[-1].english


async def test_silence_is_never_safe(engine):
    d = engine.create()
    for h in d.homes:
        h.armed = True
    await engine.start(d)
    for v in d.volunteers:
        v.state = "out"
    await until(lambda: all(h.need for h in d.homes), 6)
    assert not any(h.status is Status.SAFE for h in d.homes)


async def test_picked_up_and_silent_is_an_emergency(engine):
    d = engine.create()
    h = d.home(4)
    h.armed = True
    await engine.start(d)
    await engine.answered(d, h)
    await until(lambda: h.need == "silent")
    assert h.status is Status.HELP


async def test_keys_on_a_keypad_phone(engine):
    d = engine.create()
    engine.REPLY = 5
    h = d.home(10)
    h.armed = True
    await engine.start(d)
    await engine.answered(d, h)
    await engine.says(d, h, "2")
    assert h.asking == "need" and h.status is Status.HELP
    await engine.says(d, h, "1")
    assert h.need == "breathing"
    await engine.says(d, h, "1")  # it passed: they can say so later
    assert h.status is Status.SAFE


async def test_most_urgent_gets_the_nearest_fit(engine):
    d = engine.create()
    engine.PACE = 5
    d.began = 1
    for v in d.volunteers:
        v.state = "out"
    await engine.needs(d, d.home(4), "medicine")
    await engine.needs(d, d.home(1), "breathing")
    d.volunteer(1).state = "free"
    await engine.dispatch(d)
    assert d.home(1).volunteer == 1 and not d.home(4).volunteer
    d.volunteer(3).state = "free"
    await engine.dispatch(d)
    assert d.home(4).volunteer == 3  # a bike can carry medicine


async def test_neighbours_and_volunteers_see_only_what_they_need(engine):
    d = engine.create()
    assert "asthma" not in str(home_view(d, d.home(1))) + str(volunteer_view(d, d.volunteer(1)))


async def test_delete_leaves_nothing(engine):
    d = engine.create()
    await engine.delete(d)
    assert not engine.db.execute("SELECT count(*) FROM drills").fetchone()[0]


@pytest.mark.parametrize("text,status,need,doubt", [
    ("Safe", "safe", "", False), ("నేను బాగానే ఉన్నాను", "safe", "", False), ("సేఫ్ ఏ అండి", "safe", "", False),
    ("not safe", "help", "", False), ("నాకు ఊపిరి ఆడటం లేదు", "help", "breathing", False), ("సహాయం కావాలి", "help", "", False),
    ("ఇంట్లోకి నీళ్ళు వచ్చాయి", "help", "water", False), ("I'm okay but water is coming in", "safe", "", True),
    ("my mother cannot walk", "help", "walk", False), ("తెలియదు అండి", "unseen", "", False), ("hello hello", "unclear", "", False)])
def test_simple_rules(text, status, need, doubt):
    heard = ears.by_rules(text)
    assert (heard.status, heard.need, heard.doubt) == (status, need, doubt)


async def test_most_urgent_home_borrows_a_volunteer(engine):
    d = engine.create()
    d.began = 1
    lakshmi, water = d.home(1), d.home(3)
    ravi, sita, anitha = d.volunteer(1), d.volunteer(2), d.volunteer(5)
    sita.state = "out"
    for h, v, need in ((lakshmi, ravi, "breathing"), (water, anitha, "water")):
        h.need, h.status, h.volunteer = need, Status.HELP, v.number
        v.state, v.home = "going", h.number
    await engine.drops(d, ravi)
    assert lakshmi.volunteer == anitha.number   # the car goes to the breathing trouble
    assert water.volunteer == 4                 # and the free boat to the water


async def at_the_question(engine, number, lang="en"):
    d = engine.create()
    engine.REPLY, engine.WALK = 5, 5
    h = d.home(number)
    h.armed, h.lang = True, lang
    await engine.start(d)
    await engine.answered(d, h)
    await engine.says(d, h, "We are fine")
    assert h.asking == "move" and h.status is not Status.SAFE
    return d, h


async def test_a_refusal_is_respected_and_passed_on_word_for_word(engine):
    d, h = await at_the_question(engine, 4)
    await engine.says(d, h, "No, I am staying")
    assert h.asking == "why" and "nobody will force you" in h.lines[-1].text
    await engine.says(d, h, "Who will feed my goats?")
    assert (h.status, h.reason, h.words, h.asking) == (Status.STAYING, "animals", "Who will feed my goats?", "")
    await engine.answer(d, "animals", "షెడ్ ఉంది.", "There is a shed.")
    assert "There is a shed." in h.lines[-1].text and h.asking == "again_move"
    await engine.says(d, h, "2")
    assert h.status is Status.STAYING and h.final and h.words == "Who will feed my goats?"
    assert await engine.answer(d, "animals", "షెడ్ ఉంది.", "There is a shed.") == 0  # a second no is final, nobody keeps pushing
    await engine.says(d, h, "1")   # changed their mind later
    assert h.status is Status.MOVING
    await engine.says(d, h, "Yes, we reached")
    assert h.status is Status.SAFE and "reached the shelter" in h.note


async def test_no_vehicle_gets_a_vehicle(engine):
    d, h = await at_the_question(engine, 4)
    await engine.says(d, h, "How will we go, we have no vehicle")
    assert h.need == "ride" and d.volunteer(h.volunteer).vehicle in ("car", "auto")


async def test_danger_while_talking_about_the_shelter_comes_first(engine):
    d, h = await at_the_question(engine, 4)
    await engine.says(d, h, "No, my father has chest pain")
    assert h.status is Status.HELP and h.need == "breathing"


async def test_leaving_home_is_not_the_same_as_reaching(engine):
    d, h = await at_the_question(engine, 4)
    engine.WALK = engine.REPLY = .02
    await engine.says(d, h, "1")
    assert h.status is Status.MOVING
    await until(lambda: h.need == "route")
    assert h.status is Status.HELP


async def test_family_sees_no_health_details(engine):
    d = engine.create()
    engine.PACE = 5
    d.began = 1
    await engine.needs(d, d.home(1), "breathing")
    seen = str(family_view(d, d.home(1))).lower()
    assert "breath" not in seen and "asthma" not in seen and "help" in seen


@pytest.mark.parametrize("text, asking, move, reason", [
    ("మేము రాము, గేదెలు ఉన్నాయి", "move", "no", "animals"), ("వస్తాం", "move", "yes", ""), ("సరే బయల్దేరుతున్నాం", "again_move", "yes", ""),
    ("దొంగలు పడతారు", "why", "no", "theft"), ("బండి లేదు", "why", "no", "ride"), ("మా అమ్మ నడవలేదు", "why", "no", "elder"),
    ("we have not reached", "reached", "", ""), ("షెల్టర్ కి చేరాం", "reached", "yes", ""), ("I don't want to", "move", "no", ""),
    ("okay we will bring the buffaloes", "again_move", "yes", ""),
])
def test_hearing_yes_no_and_why(text, asking, move, reason):
    heard = ears.move_by_rules(text, asking)
    assert (heard.move, heard.reason) == (move, reason)


@pytest.mark.parametrize("question, expect", [
    ("Who is still stuck?", "Lakshmi"), ("Who is not leaving and why?", "Salim"), ("What about Yesu Babu?", "Yesu Babu"),
    ("ఇంకా ఎవరికి సహాయం కావాలి?", "లక్ష్మి"), ("Which volunteers are free?", "Ravi"), ("How is it going?", "12 homes"),
])
async def test_officer_asks_and_the_answer_comes_from_live_data(engine, question, expect):
    d = engine.create()
    engine.PACE = 50
    d.began = 1
    d.volunteer(2).state = d.volunteer(5).state = "out"
    d.home(1).need, d.home(1).status = "breathing", Status.HELP
    await engine.stays(d, d.home(6), "animals", "Two buffaloes")
    d.home(7).status = Status.SILENT
    text, english, lang = await desk.answer(d, question)
    assert expect in text and (lang == "te") == ("ల" in expect)


async def test_a_drill_from_an_older_version_does_not_stop_the_app(tmp_path):
    import sqlite3
    db = sqlite3.connect(tmp_path / "old.db")
    db.execute("CREATE TABLE drills (key TEXT PRIMARY KEY, body TEXT NOT NULL)")
    db.execute("INSERT INTO drills VALUES ('old', '{\"homes\": [{\"script\": []}]}')")
    db.commit()
    assert Engine(str(tmp_path / "old.db"), None).drills == {}


async def test_elevenlabs_speaks_once_per_line_and_sarvam_steps_in(tmp_path, monkeypatch):
    import httpx
    from app import sarvam, voice
    from app.config import settings
    asked, status = [], [200]
    def reply(request):
        asked.append(request)
        return httpx.Response(status[0], content=b"mp3")
    async def other(text, lang): return b"sarvam"
    monkeypatch.setattr(voice, "_client", httpx.AsyncClient(transport=httpx.MockTransport(reply)))
    monkeypatch.setattr(voice, "_rest_until", 0.0)
    monkeypatch.setattr(sarvam, "SPOKEN", tmp_path)
    monkeypatch.setattr(sarvam, "enabled", lambda: True)
    monkeypatch.setattr(sarvam, "speak", other)
    monkeypatch.setattr(settings, "elevenlabs_api_key", "test-key")
    assert [await voice.speak("సేఫ్ ఆ?", "te") for _ in range(2)] == [b"mp3", b"mp3"]
    assert len(asked) == 1 and b'"language_code":"te"' in asked[0].content.replace(b" ", b"")
    status[0] = 401
    assert await voice.speak("new line", "en") == b"sarvam"
    assert await voice.speak("another", "en") == b"sarvam" and len(asked) == 2  # rests for a minute
    assert await voice.speak("సేఫ్ ఆ?", "te") == b"mp3"  # kept lines still play


async def on_a_call(engine, number=1):
    d = engine.create()
    engine.REPLY, engine.PACE = 5, 50
    h = d.home(number)
    h.armed, h.talk, h.lang = True, True, "en"
    await engine.start(d)
    await engine.answered(d, h)
    return d, h


async def test_a_spoken_call_has_no_keys_and_answers_questions(engine):
    d, h = await on_a_call(engine)
    assert "Press" not in h.lines[-1].text and "only a drill" in h.lines[-1].text and "AI assistant" in h.lines[-1].text
    await engine.says(d, h, "Who are you?")
    assert "not a person" in h.lines[-1].text and h.lines[-1].text.endswith("So, are you safe?")
    await engine.says(d, h, "Will there be food there?")
    assert "passing your question to the officer" in h.lines[-1].text and any("Will there be food" in l[1] for l in d.log)
    await engine.says(d, h, "wait one minute")
    assert "stay on the line" in h.lines[-1].text and h.asking == "self"
    await engine.says(d, h, "I can't breathe properly")
    assert h.need == "breathing"


async def test_okay_never_cancels_help(engine):
    d, h = await on_a_call(engine)
    await engine.says(d, h, "my chest pain is bad")
    lines_so_far = len(h.lines)
    await engine.says(d, h, "okay, thank you")
    assert h.status is Status.HELP and h.need and len(h.lines) == lines_so_far + 1
    await engine.says(d, h, "I am fine now")
    assert h.status is Status.HELP and h.asking == "sure"
    await engine.says(d, h, "yes")
    assert h.need == "breathing" and h.status is Status.HELP


async def test_okay_is_not_reaching_the_shelter(engine):
    d, h = await on_a_call(engine, 4)
    await engine.says(d, h, "we are fine")
    await engine.says(d, h, "okay we will come")
    assert h.status is Status.MOVING
    await engine.says(d, h, "yes okay")
    assert h.status is Status.MOVING
    await engine.says(d, h, "we have reached the school")
    assert h.status is Status.SAFE and h.sheltered


async def test_the_officer_can_call_one_home_again(engine):
    d, h = await on_a_call(engine, 9)
    await engine.says(d, h, "safe")
    assert h.status is Status.SAFE
    await engine.ring_again(d, h)
    assert h.status is Status.ALARM and not h.lines


def test_the_agents_own_voice_is_not_an_answer():
    from app.main import own_voice
    line = "Good. But sea water may reach your house tonight. Will you come to the school shelter?"
    assert own_voice("water may reach your house tonight", line)
    assert not own_voice("yes we will come", line) and not own_voice("safe", line)
    ask = "మీరు, ఇంట్లో వాళ్ళు అందరూ సేఫ్ ఆ?"
    assert own_voice("మీరు ఇంట్లో వాళ్ళు అందరూ సేఫ్ ఆ", ask)
    for answer in ("నేను సేఫ్ కానీ పక్కింటి వాళ్ళు సేఫ్ కాదు", "మా ఇంట్లో వాళ్ళు అందరూ సేఫ్", "ఇంట్లో వాళ్ళు అందరూ సేఫ్", "ప్రసాద్ వాళ్ళింట్లో గోడ కూలింది"):
        assert not own_voice(answer, ask)


async def test_three_calls_then_both_named_neighbours_then_the_door(engine):
    d = engine.create()
    d.began = 1
    h, first, second = d.home(7), d.home(8), d.home(5)
    first.status = second.status = Status.SAFE
    first.script = second.script = {"neighbour": "3"}
    await engine.alarm(d, h)
    await until(lambda: h.need == "door")
    log = " | ".join(t for _, t, _ in d.log)
    assert h.tries == 3 and h.asked == [8, 5]
    assert log.index("first neighbour") < log.index("second neighbour") < log.index("no answer to 3 calls. Urgency")


async def test_many_silent_phones_look_like_a_dead_network(engine):
    d = engine.create()
    engine.PACE = .02
    d.cut = True
    await engine.start(d)
    await until(lambda: d.outage and sum(h.need == "door" for h in d.homes) >= 3)
    assert "network may be down" in " ".join(t for _, t, _ in d.log)
    d.home(8).need = d.home(7).need = "door"
    assert d.home(5).urgency > d.home(11).urgency  # an ill person before a healthy family
    await engine.network(d, False)
    assert not d.outage


async def test_one_silent_phone_is_not_an_outage(engine):
    d = engine.create()
    await engine.start(d)
    await until(lambda: d.home(7).status is Status.SAFE, 6)
    assert not d.outage


async def test_a_friend_registers_and_survives_a_second_round(engine):
    d = engine.create()
    h = engine.register(d, "Asha", "en", 3, ["baby"], [4, 6])
    assert h.number == 13 and h.extra == 8 and "baby" not in str(home_view(d, d.home(4)))
    await engine.ring_again(d, h)
    assert d.solo and h.status is Status.ALARM and d.home(1).status is Status.WAITING
    await engine.start(d)  # the officer can still start the round
    assert not d.solo and d.home(1).status is Status.ALARM and h.name == "Asha" and h.neighbour == 4


async def test_a_volunteer_reopens_a_safe_home_and_adds_a_missing_one(engine):
    d = engine.create()
    d.began, v = 1, d.volunteer(1)
    await engine.safe(d, d.home(4), "Mary said they are safe.")
    await engine.report(d, v, 4, "", 1, "hurt")
    await engine.report(d, v, 0, "Ramana", 4, "water")
    assert d.home(4).status is Status.HELP and d.homes[-1].name == "Ramana" and d.homes[-1].need == "water"


def test_the_friends_link_is_guarded(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import limits, main
    from app.config import settings
    monkeypatch.setattr(settings, "database", str(tmp_path / "x.db"))
    monkeypatch.setattr(limits, "_db", None)
    main.wrong.clear()
    outside = {"cf-connecting-ip": "1.2.3.4"}
    with TestClient(main.app) as web:
        assert web.post("/api/drills", headers=outside).status_code == 200
        monkeypatch.setattr(settings, "drills_a_day", 1)
        assert web.post("/api/drills", headers={"x-forwarded-for": "1.2.3.4"}).status_code == 429  # one a day here, and it is used
        key = web.post("/api/drills").json()["key"]
        code = web.get(f"/api/drills/{key}/invite").json()["room"]
        join = web.get(f"/api/room/{code}", headers=outside).json()["join"]
        who = {"name": "Asha", "neighbours": [1, 2], "agrees": True}
        assert web.post(f"/api/join/{join}/register", json={**who, "agrees": False}).status_code == 422
        assert web.post(f"/api/join/{join}/register", json={**who, "neighbours": [1, 3]}).status_code == 422  # 3 has no phone
        token = web.post(f"/api/join/{join}/register", json=who).json()["token"]
        assert web.post(f"/api/person/{token}/call").status_code == 200
        assert [web.get("/api/room/0000").status_code for _ in range(16)][-1] == 429


async def test_warning_first_then_the_calls(engine):
    d = engine.create()
    await engine.start(d, .3)
    assert d.calls_at and all(h.status is Status.WAITING for h in d.homes) and home_view(d, d.homes[0])["calls_in"] > 0
    await asyncio.sleep(.1)
    assert d.homes[0].status is Status.WAITING
    await until(lambda: not d.calls_at and d.homes[0].status is not Status.WAITING, 2)
    e = engine.create()
    await engine.start(e, 60)
    await engine.start(e, 60)  # "Call them now"
    assert not e.calls_at and e.homes[0].tries == 1


@pytest.mark.parametrize("text,quick", [
    ("We are safe", True), ("మేము బాగానే ఉన్నాం", True), ("I can't breathe", True), ("నాకు ఊపిరి ఆడటం లేదు", True),
    ("We are not safe", False), ("మేము సేఫ్ గా లేము", False), ("safe but my mother can't walk", False), ("Are we safe?", False),
    ("No breathing trouble here", False), ("ఊపిరి ఇబ్బంది లేదు", False), ("We are safe, my mother fell down", False)])
def test_only_plain_answers_skip_the_ai(text, quick):
    assert ears.easy(text, ears.by_rules(text)) is quick


@pytest.mark.parametrize("text,quick", [("Yes, we will come", True), ("సరే, వస్తాం", True), ("అవును", True), ("okay but not now", False),
                                        ("ఆవు ఉంది", False), ("Will it be safe there?", False), ("సరే కానీ రాలేము", False)])
def test_only_a_plain_yes_to_the_shelter_skips_the_ai(text, quick):
    assert ears.easy(text, ears.move_by_rules(text, "move"), True) is quick


def test_small_sound_unpacks_to_a_normal_wav():
    from app import small
    body = b"SAFE" + (8000).to_bytes(2, "little") + bytes([0x17, 0x80, 0x3f]) * 3000
    wav = small.wav(body)
    assert wav[:4] == b"RIFF" and len(wav) == 44 + 9000 * 4 and wav[24:28] == (8000).to_bytes(4, "little")


# ---------- a spoken call that answers what was said

def talk_engine(tmp_path, monkeypatch, answers):
    from app import sarvam
    e = Engine(str(tmp_path / "talk.db"), Hub())
    async def think(system, user, schema):
        if "reply" not in schema["properties"]:
            return {"english": "x"}
        return {"status": "unclear", "need": "", "near": "", "near_need": "", "move": "", "reason": "", "ask": "", "reply": "", **answers.pop(0)}
    monkeypatch.setattr(sarvam, "enabled", lambda: True)
    monkeypatch.setattr(sarvam, "think", think)
    d = e.create()
    d.began = 1
    for h in d.homes:
        h.script = {}
    return e, d


async def test_a_neighbour_in_trouble_gets_the_help_not_the_caller(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{"status": "safe", "near": "unsure", "reply": "అయ్యో. ఏమైందండి?"}, {"near": "second", "near_need": "walk", "reply": "అర్థమైందండి."}])
    h = next(h for h in d.homes if h.lang == "te" and not h.low and h.second and h.line != "none")
    h.talk, h.status, h.asking = True, "asking", "self"
    await e.says(d, h, "యా, నేను సేఫ్ కానీ మా పక్కింటోళ్ళు సేఫ్ కాదు.")
    assert h.asking == "which" and not h.need and "అయ్యో." in h.lines[-1].text
    await e.says(d, h, "రెండో ఇల్లు, నడవలేరు")
    x = d.home(h.second)
    assert x.need == "walk" and h.status == "safe" and not h.need


async def test_a_plain_yes_means_safe_only_when_that_was_asked(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{}, {}])
    h = next(h for h in d.homes if h.lang == "te" and not h.low and h.line != "none")
    h.talk, h.status, h.asking = True, "asking", "self"
    await e.says(d, h, "ఆ.")
    assert h.status == "asking"  # one small sound can be a breath: ask once more
    await e.says(d, h, "ఆ.")
    assert h.status == "safe"
    h.status, h.asking = "help", "need"
    await e.says(d, h, "ఆ.")
    assert h.asking == "need" and not h.need  # asked once more, nobody is sent for nothing


async def test_the_ai_answers_but_the_rules_ask(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{"ask": "other", "reply": "I'm an AI, so no lunch for me."}, {"status": "help", "need": "breathing", "reply": "I hear you. An ambulance will come in 5 minutes."}])
    h = next(h for h in d.homes if h.lang == "en" and not h.low and h.line != "none")
    h.talk, h.status, h.asking = True, "asking", "self"
    await e.says(d, h, "did you have your lunch")
    assert h.lines[-1].text == "I'm an AI, so no lunch for me. So, are you safe?"
    await e.says(d, h, "my mother cannot breathe")
    told = " ".join(s.text for s in h.lines)
    assert h.need == "breathing" and "I hear you." in told and "ambulance" not in told and "nearest volunteer" in told


def test_promises_and_the_wrong_language_are_dropped():
    from app import ears
    assert ears.vet("Okay. Police will come now. Are you safe?", "en") == ["Okay.", "Are you safe?"]
    assert ears.vet("సరేనండి. రవి 3 నిమిషాల్లో వస్తారు. Stay calm.", "te") == ["సరేనండి."]
    assert ears.next_door("నేను safe కానీ మా పక్కింటోళ్ళు safe కాదు") == "unsure"


async def test_a_phone_without_signal_is_silent_and_is_called_again_when_it_returns(engine):
    d = engine.create()
    engine.PACE = 50
    h = d.home(9)
    h.armed = True
    await engine.start(d)
    h.armed = False  # the signal goes while it rings
    await until(lambda: h.status is Status.SILENT)
    assert h.tries == 3 and not any(s.who == h.name for s in h.lines)  # the script never answers for a real phone
    engine.RING = 5
    h.armed = True
    await engine.back(d, h)
    assert h.status is Status.ALARM and h.tries == 1
    await engine.answered(d, h)
    h.armed = False  # and now in the middle of the call
    await engine.quiet(d, h)
    assert h.status is Status.ALARM and not h.need


async def test_when_the_ai_says_nothing_the_words_still_count(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{"status": "safe", "near": "unsure"}, {}, {"status": "unclear", "ask": "other", "reply": "I see. Is anyone at home with you?"}])
    h = next(h for h in d.homes if h.lang == "te" and not h.low and h.second and h.line != "none")
    h.talk, h.status, h.asking = True, Status.ASKING, "self"
    await e.says(d, h, "మేము సేఫ్, పక్కింటి వాళ్ళు కాదు")
    from app import lines
    await e.says(d, h, lines.name(d.home(h.second).name, "te") + " వాళ్ళింట్లో గోడ కూలింది")
    assert d.home(h.second).need == "trapped" and h.status is Status.SAFE
    x = next(h for h in d.homes if h.lang == "en" and h.line != "none")
    x.talk, x.status, x.asking = True, Status.ASKING, "self"
    await e.says(d, x, "I am at work")
    assert x.lines[-1].text == "I see. So, are you safe?"  # a yes to another question must never count as safe


def test_a_wife_in_labour_is_found_without_the_ai():
    assert ears.by_rules("my wife is pregnant and pains have started").need == "labour"
    assert not ears.by_rules("కాళ్ళ నొప్పులు వస్తున్నాయి").need


async def test_an_endless_answer_is_asked_again(monkeypatch):
    from app import sarvam
    got = ['{"status": "help", "need": "water", "reply": "aaaa', '{"status": "help", "need": "water", "reply": "bbbb']
    async def raw(*a):
        return got.pop(0)
    monkeypatch.setattr(sarvam, "_think", raw)
    assert await sarvam.think("", "", ears.TURN) == {"status": "help", "need": "water"}


async def test_words_the_ai_may_never_say(tmp_path, monkeypatch):
    talk_engine(tmp_path, monkeypatch, [
        {"ask": "other", "reply": "సరిగ్గా వినపడలేదండి."},
        {"status": "help", "reply": "వాటిని వదిలి రావడం కష్టమేనండి."},
        {"ask": "eta", "reply": "When will the power go off?"},
        {"move": "no", "reason": "theft", "reply": "I understand. Please stay inside and away from the windows."},
        {"status": "help", "need": "labour", "reply": "Please move to the village school now."}])
    who = await ears.talk("ఎవరు మాట్లాడేది", "self", "te")
    assert (who.ask, who.reply) == ("who", "")
    cattle = await ears.talk("గేదెలు కట్టేసి ఉన్నాయి ఏం చేయాలి", "self", "te")
    assert (cattle.status, cattle.ask, cattle.reply) == ("unclear", "other", "")
    power = await ears.talk("will the current go off tonight", "", "en")
    assert (power.status, power.ask, power.reply) == ("unclear", "other", "")
    shop = await ears.talk("I don't want to leave my shop", "move", "en")
    assert shop.move == "no" and shop.reply == "I understand."
    wife = await ears.talk("my wife is pregnant and pains have started", "self", "en")
    assert wife.need == "labour" and not wife.reply


async def test_help_goes_to_the_house_that_was_named(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{"status": "safe", "near": "first", "reply": "అర్థమైందండి."}, {"near": "first", "near_need": "trapped", "reply": "మేరీ గారి ఇంట్లో గోడ కూలిందా."}])
    h = next(h for h in d.homes if h.lang == "te" and not h.low and h.second and h.line != "none")
    x = next(x for x in d.homes if x.name == "Prasad")
    assert x.number not in (h.neighbour, h.second)
    h.talk, h.status, h.asking = True, "asking", "self"
    await e.says(d, h, "నేను సేఫ్ కానీ పక్కింటి వాళ్ళు సేఫ్ కాదు")
    assert h.asking == "which" and not d.home(h.neighbour).need
    await e.says(d, h, "ప్రసాద్ వాళ్ళింట్లో గోడ కూలింది")
    assert x.need == "trapped" and not d.home(h.neighbour).need and "మేరీ" not in h.lines[-1].text


async def test_when_will_they_come_is_a_question(tmp_path, monkeypatch):
    talk_engine(tmp_path, monkeypatch, [{"status": "help", "ask": "eta"}])
    heard = await ears.talk("When will they come?", "", "en")
    assert (heard.status, heard.ask) == ("unclear", "eta")


async def spoken(engine, monkeypatch, asking="self"):
    """A home on a spoken call, with the AI replaced by a list of what it was given."""
    d, given = engine.create(), []
    h = d.home(2)
    engine.BREATH, engine.REPLY = .03, 5
    d.began, h.talk, h.armed, h.real, h.script, h.status, h.asking = 1, True, True, True, {}, Status.ASKING, asking

    async def talk(text, asking, *_):
        given.append((text, asking))
        await asyncio.sleep(.02)
        return ears.Heard(status="unseen") if "తెలియదు" in text else ears.Heard(status="safe") if "safe" in text else ears.Heard(ask="other")
    monkeypatch.setattr(ears, "talk", talk)
    return d, h, given


async def test_a_sentence_cut_by_a_short_pause_is_read_whole(engine, monkeypatch):
    d, h, given = await spoken(engine, monkeypatch)
    await engine.says(d, h, "పక్కింటి")
    assert not given  # the caller only took a breath
    engine.talking(d, h)
    await engine.says(d, h, "వాళ్ళు safe.")
    assert given == [("పక్కింటి వాళ్ళు safe.", "self")]


async def test_a_half_sentence_is_answered_when_nothing_follows(engine, monkeypatch):
    d, h, given = await spoken(engine, monkeypatch)
    await engine.says(d, h, "పక్కింటి")
    engine.talking(d, h)  # a noise, no words
    await until(lambda: given)
    assert given == [("పక్కింటి", "self")]


async def test_words_said_while_the_ai_was_thinking_are_not_lost(engine, monkeypatch):
    d, h, given = await spoken(engine, monkeypatch)
    first = asyncio.create_task(engine.says(d, h, "Wait one second."))
    await asyncio.sleep(.005)
    await engine.says(d, h, "We are safe.")
    await first
    assert given[-1][0] == "Wait one second We are safe." and h.status is Status.SAFE


async def test_a_second_thought_about_the_neighbour_still_counts(engine, monkeypatch):
    d, h, given = await spoken(engine, monkeypatch, "neighbour:3")
    x = d.home(3)
    h.status, x.status = Status.SAFE, Status.ASKING
    x.asked = [2, 12]
    await engine.says(d, h, "తెలియదు అండి")
    assert x.status is not Status.SAFE and x.need == "door"
    await engine.says(d, h, "వాళ్ళు safe అండి")
    assert given[-1][1] == "neighbour:3" and x.status is Status.SAFE


def test_unfinished_and_unsure_words():
    assert all(ears.unfinished(t) for t in ("పక్కింటి", "పక్కింటి.", "we are safe but", "మా"))
    assert not any(ears.unfinished(t) for t in ("అవును", "వాళ్ళు safe", "Bye bye.", "మేము సేఫ్", "ledu"))
    rules = ears.by_rules("ఆ safe అయినా ఉన్నారు.")
    assert not ears.easy("ఆ safe అయినా ఉన్నారు.", rules)  # they are safe: who?
    assert ears.easy("మేము అందరం సేఫ్ గా ఉన్నాం", ears.by_rules("మేము అందరం సేఫ్ గా ఉన్నాం"))
    assert ears.re.search(ears.MAYBE_NOT, "వాళ్ళు safe కదనుకుంటా.")


async def test_a_closed_page_rings_with_a_notification(engine, monkeypatch):
    from app import push
    sent = []

    async def send(phone, title, text, path):
        sent.append((title, path))
        return True
    monkeypatch.setattr(push, "send", send)
    d = engine.create()
    h = d.home(2)
    h.push, h.real, engine.RING_CLOSED, engine.CALLS = {"endpoint": "x"}, True, .05, 2
    await engine.start(d)
    assert h.real and h.status is Status.ALARM  # the script does not answer for a real phone
    await until(lambda: h.status is Status.SILENT)
    assert sent == [("Foresight is calling", f"/call/{h.token}")] * 2


def test_push_goes_only_to_browser_services():
    from app import push
    assert push.allowed("https://fcm.googleapis.com/fcm/send/abc") and push.allowed("https://web.push.apple.com/x")
    assert not any(push.allowed(u) for u in ("http://127.0.0.1:8000/", "https://evil.com/fcm.googleapis.com/", "https://fcm.googleapis.com.evil.com/", "https://evilpush.apple.com/x"))


# ---------- Dec 29, from the second round of real calls

@pytest.mark.parametrize("text, lacks", [
    ("బియ్యం ఉన్నాయి కానీ నీళ్ళు లేవు", "water"), ("అన్నీ ఉన్నాయండి", "none"), ("Yes we have enough", "none"), ("no rice and no medicines", "food medicine"),
    ("బియ్యం, నీళ్ళు, మందులు ఉన్నాయి", "none"), ("We have rice, but the drinking water is finished", "water"), ("we don't have rice and water", "food water"),
    ("rice and water are there but medicines are not", "medicine"), ("రేషన్ అయిపోయింది", "food"), ("లేవు", "some"), ("ఏం ఇబ్బంది లేదు", "none"), ("no problem, all is there", "none"),
    ("మందులు అయిపోయాయి", "medicine"), ("తాగే నీళ్ళు లేవు", "water"), ("what", ""), ("the weather", "")])
def test_what_is_short_for_the_night(text, lacks):
    assert ears.food_by_rules(text).lacks == lacks


def test_water_in_the_house_is_not_a_question_of_drinking():
    for text in ("ఇంట్లోకి నీళ్ళు వచ్చేశాయి", "water is coming into the house"):
        assert ears.food_by_rules(text).need == "water"
    assert ears.short_by_rules("బియ్యం అండి").lacks == "food" and ears.short_by_rules("everything").lacks == "food water medicine"


async def test_a_safe_caller_is_asked_about_food_and_a_volunteer_goes(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [])
    h = d.home(9)
    h.talk = h.real = h.armed = True
    h.status, h.asking = Status.ASKING, "self"
    await e.says(d, h, "yes we are safe")
    assert h.status is Status.SAFE and h.asking == "food" and "rice" in h.lines[-1].text
    await e.says(d, h, "no")
    assert h.asking == "short"
    await e.says(d, h, "rice")
    assert h.need == "supplies" and h.supplies == "Short of rice" and h.volunteer
    v = d.volunteer(h.volunteer)
    v.state = "there"
    await e.done(d, v)
    assert h.status is Status.SAFE and h.supplies.endswith("short of rice") and not h.asking


async def test_enough_food_or_no_answer_never_undoes_safe(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [])
    h = d.home(9)
    h.talk = h.real = h.armed = True
    h.status, h.asking = Status.ASKING, "self"
    await e.says(d, h, "yes we are safe")
    await e.says(d, h, "yes we have everything")
    assert h.status is Status.SAFE and not h.asking and h.supplies == "Enough for tonight"
    h.asking, h.supplies, h.unclear = "food", "", 0
    await e.quiet(d, h)
    await e.quiet(d, h)
    assert h.status is Status.SAFE and not h.asking and not h.need and h.supplies.startswith("Not clear")


async def test_what_is_not_arriving_and_rescue_is_help(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{"status": "safe", "move": "yes", "ask": "other", "reply": "Sorry, I did not catch that."}, {"ask": "other", "reply": "I am glad."}])
    h = d.home(4)
    h.talk, h.status, h.asking = True, Status.MOVING, "reached"
    await e.says(d, h, "What?")
    assert h.status is Status.MOVING and not h.sheltered
    await e.says(d, h, "Nothing. Yeah, I'm coming out, please send your rescue.")
    assert h.status is Status.HELP and h.asking == "need"
    assert not ears.cries("no need to send anybody, we are fine")


async def test_thanks_sends_nobody_to_a_neighbour(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{"near": "first", "ask": "other", "reply": "I will tell the officer."}, {"status": "safe", "near": "first"}])
    h = d.home(9)
    h.talk, h.status, h.asking, h.supplies = True, Status.SAFE, "", "Enough for tonight"
    await e.says(d, h, "what about our neighbours")
    await e.says(d, h, "sir thank you")
    assert not any(x.need for x in d.homes)


async def test_the_chosen_language_never_changes(monkeypatch):
    from app import main, sarvam
    asked = []

    async def hear(wav, lang):
        asked.append(lang)
        return "I am safe, thank you very much"
    monkeypatch.setattr(sarvam, "hear", hear)
    h = Engine.create.__globals__["colony"]().home(1)
    assert await main.listened(b"", h.lang, h) and asked == ["te"] and h.lang == "te"
    assert ears.vet("Okay andi, stay inside. లోపలే ఉండండి.", "te") == ["లోపలే ఉండండి."]
    assert ears.vet("లోపలే ఉండండి. Stay inside.", "en") == ["Stay inside."]


async def test_area_colours_follow_fixed_rules(engine):
    from app.world import areas
    d = engine.create()
    assert all(a["level"] == "" and not a["worst"] for a in areas(d))
    d.began = 1
    for h in d.homes:
        h.status = Status.SAFE
    assert {a["level"] for a in areas(d)} == {"green"} and not any(a["worst"] for a in areas(d))
    d.home(8).status = Status.MOVING
    d.home(5).status, d.home(5).need = Status.HELP, "breathing"
    d.home(6).status, d.home(6).need = Status.HELP, "supplies"
    found = {a["id"]: a for a in areas(d)}
    assert found["east"]["level"] == "red" and found["east"]["worst"] and found["east"]["why"] == "1 of 4 homes in danger"
    assert found["market"]["level"] == "orange" and found["west"]["level"] == "green" and sum(a["worst"] for a in found.values()) == 1
    assert "East lane is worst hit" in (await desk.answer(d, "Which area is worst?"))[0]


async def test_the_neighbours_closed_door_is_not_the_callers_emergency(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [{"status": "help", "reply": "అయ్యో, అప్పారావు గారు తలుపు తీయట్లేదా."}])
    h = d.home(1)
    h.talk, h.status, h.asking = True, Status.ASKING, "self"
    await e.says(d, h, "పక్కింటి ముసలాయన తలుపు తీయట్లేదు, మేము బాగానే ఉన్నాం")
    assert h.asking == "which" and not h.need and "అయ్యో" not in h.lines[-1].text
    assert ears.food_by_rules("I bought groceries yesterday but my father's sugar tablets are over").lacks == "medicine"


@pytest.mark.parametrize("need,lang,words", [("water", "en", "sending rescue"), ("water", "te", "సహాయ బృందాన్ని"), ("supplies", "en", "is coming by")])
async def test_rescue_is_said_only_when_somebody_is_really_coming(tmp_path, monkeypatch, need, lang, words):
    e, d = talk_engine(tmp_path, monkeypatch, [])
    h = d.homes[0]
    h.lang, h.status, h.need = lang, "help", need
    said = []

    async def tell(d, person, key, **parts):
        if person is h:
            said.append(lines.line(key, lang, **parts))
    monkeypatch.setattr(e, "tell", tell)
    for v in d.volunteers:
        v.state = "gone"
    await e.dispatch(d)
    assert not said
    v = d.volunteers[0]
    v.state, v.home, v.minutes, h.volunteer = "offered", h.number, 4, v.number
    await e.accepts(d, v)
    assert words in said[-1] and ("rescue" in said[-1]) == (need == "water" and lang == "en")


async def test_the_call_of_dec_30(tmp_path, monkeypatch):
    """Charan's own call: not safe, a weak house, asked again, and who is Sita."""
    e, d = talk_engine(tmp_path, monkeypatch, [{"status": "help", "reply": "I am sorry. What is the trouble?"}])
    h = next(h for h in d.homes if h.lang == "en" and not h.low and h.line != "none")
    h.talk, h.status, h.asking = True, "asking", "self"
    await e.says(d, h, "I'm not safe at home.")
    assert "arranging help" in h.lines[-1].text and h.asking == "need"
    await e.needs(d, h, "other")
    assert "asked for help" not in h.lines[-1].text
    v = d.volunteer(h.volunteer)
    await e.accepts(d, v)
    turn = v.turn
    assert any("sending rescue" in s.text for s in h.lines[-2:])
    await e.needs(d, h, "other")
    assert v.state == "going" and v.turn == turn and "sending rescue" in h.lines[-1].text
    await e.act(d, h, "please send help", "", ears.Heard(status="help"), "", "", False)
    assert v.state == "going" and v.turn == turn and "sending rescue" in h.lines[-1].text and h.asking == ""
    from app.engine import Said
    h.lines.append(Said(who=h.name, text="x"))
    await e.act(d, h, f"Who is {v.name}?", "", ears.Heard(status="help", ask="other"), "", "", False)
    assert h.lines[-1].text == f"{v.name} is the volunteer who is coming to help you."
    assert ears.who_comes("సీత ఎవరు?") and not ears.who_comes("మీరు ఎవరు?") and not ears.who_comes("Who are you?")
    before = len(h.lines)
    h.status, h.need = Status.SAFE, ""
    await e.act(d, h, "Uh-huh.", "", ears.Heard(), "", "", False)
    assert len(h.lines) == before


async def test_an_answer_to_older_words_is_not_said(tmp_path, monkeypatch):
    """The caller speaks again while the answer is being made: only the newest words are answered. A noise brings it back."""
    e, d = talk_engine(tmp_path, monkeypatch, [{"ask": "other", "reply": "I am an AI."}, {"ask": "other", "reply": "It is a drill."}, {"ask": "other", "reply": "Take rice."}])
    h = next(h for h in d.homes if h.lang == "en" and not h.low and h.line != "none")
    h.talk, h.status, h.asking, h.armed = True, "asking", "self", True
    sent, go = [], asyncio.Event()

    async def send(token, message):
        if token == h.token and message.get("type") == "say":
            sent.append(message["text"])

    async def sound(text, lang):
        await go.wait()
        return ""
    monkeypatch.setattr(e.hub, "send", send)
    monkeypatch.setattr(e, "sound", sound)
    first = asyncio.create_task(e.says(d, h, "did you eat"))
    await until(lambda: h.lines and h.lines[-1].who == "Foresight")
    e.talking(d, h)
    go.set()
    await first
    assert not sent
    await e.says(d, h, "is this a game")
    assert sent[0] == "It is a drill." and "I am an AI." not in sent
    sent.clear()
    go.clear()
    third = asyncio.create_task(e.says(d, h, "what should I cook"))
    await until(lambda: "rice" in h.lines[-1].text)
    e.talking(d, h)
    go.set()
    await third
    assert not sent
    await e.noise(d, h)
    assert sent[0] == "Take rice."


@pytest.mark.parametrize("text,need,want", [("I'm not safe at home", "water", ""), ("the kitchen is full of water", "water", "water"),
                                            ("మా నాన్నకి శ్వాస అందట్లేదు", "breathing", "breathing"), ("నేను ఇంట్లో సేఫ్ గా లేను", "water", "")])
async def test_the_ai_never_guesses_the_trouble(monkeypatch, text, need, want):
    from app import sarvam

    async def think(*_):
        return {"status": "help", "need": need, "near": "", "near_need": "", "move": "", "reason": "", "ask": "", "reply": "I hear you."}
    monkeypatch.setattr(sarvam, "enabled", lambda: True)
    monkeypatch.setattr(sarvam, "think", think)
    heard = await ears.talk(text, "self", "en")
    assert heard.status == "help" and heard.need == want


def test_your_name_is_a_question_and_files_are_fresh():
    from fastapi.testclient import TestClient

    from app.main import app
    assert ears.aside("మీ పేరు ఏంటి") == "who" and ears.aside("what is your name") == "who"
    assert TestClient(app).get("/talk.js").headers["cache-control"] == "no-cache"


async def test_the_call_ends_by_itself(tmp_path, monkeypatch):
    e, d = talk_engine(tmp_path, monkeypatch, [])
    h = next(h for h in d.homes if h.lang == "en" and not h.low and h.line != "none")
    h.talk, h.armed, h.status, h.asking = True, True, "asking", "self"
    assert not home_view(d, h)["over"]
    await e.needs(d, h, "water")
    assert not home_view(d, h)["over"]  # nobody is coming yet, so stay on the line
    await e.accepts(d, d.volunteer(h.volunteer))
    said = [s.text for s in h.lines]
    assert "as soon as possible" in said[-2] and "not alone" in said[-1]
    h.asking = ""
    assert home_view(d, h)["over"]
    await e.alarm(d, h)
    assert not home_view(d, h)["over"]
    await e.safe(d, h, "safe")
    h.asking = ""
    assert home_view(d, h)["over"]
    d2 = e.drills[d.key]
    h.over, h.supplies, h.asking = False, "", "food"
    await e.stock(d2, h, ears.food_by_rules("yes we have enough rice water and medicine"))
    assert home_view(d, h)["over"]
