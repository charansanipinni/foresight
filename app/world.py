"""The colony, its people and the volunteers. Everything here is made up for a drill."""

import secrets
import time
from enum import StrEnum

from pydantic import BaseModel, Field


class Status(StrEnum):
    WAITING = "waiting"      # nobody has asked yet
    ALARM = "alarm"          # the alarm is sounding
    ASKING = "asking"        # talking right now
    SAFE = "safe"
    HELP = "help"
    MOVING = "moving"        # agreed to go, not at the shelter yet
    STAYING = "staying"      # said no, and why
    SILENT = "silent"        # no answer: a neighbour is being asked, or someone is walking over


class Line(StrEnum):
    HOME = "home"            # a spare phone or tablet in home mode: it answers by itself
    KEYPAD = "keypad"        # an ordinary keypad phone
    NONE = "none"            # no phone at all: a neighbour answers for them


# What people can need, how urgent it is, and which vehicles can do it.
NEEDS = {
    "labour":    (95, "Labour pains", {"car", "auto"}),
    "breathing": (90, "Breathing trouble", {"car", "auto"}),
    "hurt":      (85, "Hurt", {"car", "auto"}),
    "water":     (80, "Water in the house", {"boat", "car"}),
    "trapped":   (80, "Trapped", {"boat", "car", "auto"}),
    "silent":    (70, "Picked up but went silent", {"car", "auto", "bike", "boat"}),
    "walk":      (60, "Cannot walk to the shelter", {"car", "auto"}),
    "route":     (75, "Left home, not at the shelter", {"car", "auto", "bike", "boat"}),
    "ride":      (55, "No way to reach the shelter", {"car", "auto", "boat"}),
    "medicine":  (50, "Needs medicine", {"bike", "car", "auto"}),
    "supplies":  (48, "Food or water is short", {"bike", "car", "auto", "boat"}),
    "other":     (45, "Asked for help", {"car", "auto", "bike", "boat"}),
    "door":      (40, "No answer to 3 calls", {"car", "auto", "bike", "boat"}),
}
# Why people do not leave. The first three wait for an answer from the officer, the others get a vehicle.
REASONS = {"animals": "Animals at home", "theft": "Afraid of theft", "other": "Another reason", "elder": "Somebody cannot walk", "ride": "No vehicle"}
SPEED = {"car": 9, "auto": 8, "bike": 11, "boat": 5}  # map steps a minute, a sample


class Said(BaseModel):
    who: str
    text: str
    english: str = ""
    meant: str = ""          # how it was understood, to check a call afterwards


class Home(BaseModel):
    number: int
    token: str = Field(default_factory=lambda: secrets.token_urlsafe(9))
    name: str
    lang: str = "te"
    line: Line = Line.HOME
    people: int = 1
    care: str = ""           # what the officer knows. Never sent to neighbours.
    extra: int = 0           # added to the urgency because of it
    x: float = 0
    y: float = 0
    neighbour: int = 0       # the neighbour they named at registration, asked first
    second: int = 0          # and the second one
    waited: int = 0          # how often we waited for a busy neighbour
    asked: list[int] = []    # neighbours already asked in this check
    source: str = ""         # who gave us this entry, and that they agreed
    guest: bool = False      # a friend who registered their own home for this drill
    low: bool = False        # the sea can reach it: they should move to the shelter
    family: str = ""         # who they chose to be told, and nothing about health
    family_token: str = Field(default_factory=lambda: secrets.token_urlsafe(9))
    script: dict[str, str] = {}  # what they answer to each question when nobody is playing them

    status: Status = Status.WAITING
    need: str = ""
    note: str = ""
    asking: str = ""         # self, sure, need, move, why, again_move, reached, food, short, or neighbour:<number>
    supplies: str = ""       # rice, drinking water and medicine for the night: enough, or what is short
    sheltered: bool = False  # somebody confirmed they reached the shelter
    reason: str = ""         # why they are staying
    words: str = ""          # in their own words
    final: bool = False      # heard the officer's answer and still said no
    tries: int = 0
    unclear: int = 0
    turn: int = 0            # goes up at every event, so an old timer knows it is late
    armed: bool = False      # somebody is really holding this phone
    real: bool = False       # it was a real phone in this check, also while its signal is gone. The script never answers for it
    over: bool = False       # everything is said: the call may end by itself
    talk: bool = False       # a spoken call: natural questions, no "press 1"
    push: dict = {}          # this phone agreed to ring while its page is closed
    player: str = ""         # the first name of the friend playing this home
    volunteer: int = 0
    changed: float = 0
    lines: list[Said] = []

    @property
    def urgency(self) -> int:
        if not self.need:
            return 0
        alone = (6 if self.low else 0) + (5 if self.people == 1 else 0) if self.need == "door" else 0  # silence is worse here
        return min(100, NEEDS[self.need][0] + self.extra + alone)


class Volunteer(BaseModel):
    number: int
    token: str = Field(default_factory=lambda: secrets.token_urlsafe(9))
    name: str
    lang: str = "te"
    vehicle: str
    x: float
    y: float
    state: str = "free"      # free, offered, going, there, out
    home: int = 0
    refused: list[int] = []
    minutes: int = 0
    armed: bool = False
    turn: int = 0


class Drill(BaseModel):
    key: str = Field(default_factory=lambda: secrets.token_urlsafe(12))
    join: str = Field(default_factory=lambda: secrets.token_urlsafe(6))  # friends join with this. It opens no officer page.
    place: str = "Sagar Colony"
    made: float = Field(default_factory=time.time)
    began: float = 0
    ended: float = 0
    calls_at: float = 0      # the warning is out, and the calls start at this time
    solo: bool = False       # friends are trying single calls; the officer has not started the round
    cut: bool = False        # practice: the phone network in the east of the colony is down
    outage: float = 0        # when Foresight noticed that many phones went silent together
    homes: list[Home]
    volunteers: list[Volunteer]
    past: list[list[Said]] = []  # earlier calls in this drill, so a bad answer can be looked up. Deleted with the drill
    log: list[list] = []     # [seconds since the start, text, kind]
    said: Said | None = None

    def home(self, number: int) -> Home:
        return self.homes[number - 1]

    def volunteer(self, number: int) -> Volunteer:
        return self.volunteers[number - 1]


def colony() -> Drill:
    H, K, N = Line.HOME, Line.KEYPAD, Line.NONE
    rows = [
        # name, language, line, people, care, extra, x, y, neighbour, near the sea, family, what they answer
        ("Lakshmi", "te", H, 1, "72, lives alone, asthma", 8, 27, 47, 4, False, "daughter Sravani, Hyderabad",
         {"self": "నాకు ఊపిరి ఆడటం లేదు, కొంచెం సహాయం కావాలి"}),
        ("Appa Rao", "te", K, 2, "66, keypad phone", 3, 47, 62, 6, False, "", {"self": "1", "neighbour": "వాళ్ళ ఇంట్లోకి నీళ్ళు వచ్చేశాయి"}),
        ("Nookaraju family", "te", N, 5, "No phone. A baby at home", 8, 58, 70, 2, False, "", {}),
        ("Mary", "en", H, 3, "", 0, 36, 38, 1, True, "", {"self": "Yes, we are all safe", "move": "Yes, we will go now", "reached": "We reached the shelter"}),
        ("Kondamma", "te", H, 2, "80, cannot get out of bed", 8, 69, 44, 9, False, "", {"self": "మా అమ్మ నడవలేదు, షెల్టర్ కి తీసుకెళ్ళాలి"}),
        ("Salim", "en", H, 4, "", 0, 40, 74, 2, True, "brother Imran, Vijayawada",
         {"self": "Safe, no problem here", "move": "No, if we leave the house, thieves will get in",
          "again_move": "Okay, if the police are here we will come", "reached": "We reached the shelter"}),
        ("Yesu Babu", "te", K, 1, "Fisherman, lives alone", 2, 78, 66, 8, False, "", {}),
        ("Ganga", "te", H, 4, "", 0, 85, 55, 9, True, "", {
            "self": "మేము అందరం బాగానే ఉన్నాం", "neighbour": "లేదు, పొద్దున్నుంచి కనిపించలేదు", "move": "రాము, ఇల్లు వదిలేస్తే దొంగలు పడతారు",
            "again_move": "సరే, వస్తాం", "reached": "షెల్టర్ కి వచ్చేశాం"}),
        ("Divya", "en", H, 2, "8 months pregnant", 8, 57, 33, 4, False, "", {"self": "I'm safe, my husband is here with me", "food": "Yes, we have enough"}),
        ("Prasad", "te", K, 3, "", 0, 18, 63, 1, True, "", {"self": "1", "move": "2", "why": "1", "again_move": "1", "reached": "1"}),
        ("Fatima", "en", H, 6, "", 0, 72, 27, 9, False, "", {"self": "We are safe", "food": "We have rice, but the drinking water is finished"}),
        ("Simhachalam", "te", K, 2, "", 0, 29, 81, 6, True, "", {"self": "1", "move": "1", "reached": "1"}),
    ]
    homes = [Home(number=i, name=n, lang=l, line=k, people=p, care=c, extra=e, x=x, y=y, neighbour=b, low=low, family=f, script=s)
             for i, (n, l, k, p, c, e, x, y, b, low, f, s) in enumerate(rows, 1)]
    second = {1: 6, 2: 12, 3: 12, 4: 9, 5: 11, 6: 12, 7: 5, 8: 5, 9: 11, 10: 6, 11: 5, 12: 2}
    for h in homes:
        h.second = second[h.number]
        h.source = (f"Registered by {homes[h.neighbour - 1].name}, with their consent" if h.line is Line.NONE
                    else "Registered at the village secretariat" if h.line is Line.KEYPAD else "Registered by themselves")
    volunteers = [Volunteer(number=i, name=n, vehicle=v, x=x, y=y) for i, (n, v, x, y) in enumerate([
        ("Ravi", "auto", 9, 52), ("Sita", "car", 80, 36), ("Kiran", "bike", 90, 72),
        ("Ganesh", "boat", 62, 88), ("Anitha", "car", 47, 48)], 1)]
    return Drill(homes=homes, volunteers=volunteers)


# English for the scripted Telugu lines, so the officer can read them without the AI.
SCRIPT = {
    "నాకు ఊపిరి ఆడటం లేదు, కొంచెం సహాయం కావాలి": "I can't breathe properly, I need some help",
    "వాళ్ళ ఇంట్లోకి నీళ్ళు వచ్చేశాయి": "Water has come into their house",
    "మా అమ్మ నడవలేదు, షెల్టర్ కి తీసుకెళ్ళాలి": "My mother can't walk, she must be taken to the shelter",
    "మేము అందరం బాగానే ఉన్నాం": "We are all fine",
    "లేదు, పొద్దున్నుంచి కనిపించలేదు": "No, I haven't seen him since morning",
    "రాము, ఇల్లు వదిలేస్తే దొంగలు పడతారు": "We won't come. If we leave the house, thieves will get in",
    "సరే, వస్తాం": "Okay, we will come",
    "షెల్టర్ కి వచ్చేశాం": "We have reached the shelter",
}


# The colony in four parts, for the officer's map. A home registered later belongs to the nearest part.
AREAS = [("west", "West lane", (1, 10, 12)), ("school", "School road", (4, 9)), ("market", "Market street", (2, 3, 6)), ("east", "East lane", (5, 7, 8, 11))]


def colour(d: Drill, h: Home) -> str:
    """Red: in danger now, or nobody can reach them. Green: confirmed safe. Orange: everything in between."""
    if h.volunteer and d.volunteer(h.volunteer).state == "there":
        return "orange"  # somebody is with them
    if h.status is Status.SILENT or h.need and h.urgency >= 60:
        return "red"
    return "green" if h.status is Status.SAFE and not h.need else "orange"


def areas(d: Drill) -> list[dict]:
    """Fixed rules on the live answers. An area is red when one home in it is red, and green only when every home is safe."""
    known = {number: key for key, _, numbers in AREAS for number in numbers}
    groups: dict[str, list[Home]] = {key: [] for key, _, _ in AREAS}
    for h in d.homes:
        near = known.get(h.number) or known[min(known, key=lambda n: (d.home(n).x - h.x) ** 2 + (d.home(n).y - h.y) ** 2)]
        groups[near].append(h)
    live = bool(d.began) and not d.solo and not d.calls_at
    found, score = [], {}
    for key, title, _ in AREAS:
        homes = groups[key]
        counts = {c: sum(colour(d, h) == c for h in homes) for c in ("red", "orange", "green")}
        red = [h for h in homes if colour(d, h) == "red"]
        lost = [h for h in red if h.status is Status.SILENT]
        short = [h for h in homes if h.need in ("supplies", "medicine")]
        level = "" if not live else "red" if red else "orange" if counts["orange"] else "green"
        n = len(homes)
        why = ("" if not live else ", ".join(filter(None, [
            f"{len(red) - len(lost)} of {n} homes in danger" if len(red) > len(lost) else "",
            f"{len(lost)} of {n} homes not reached" if lost else ""])) if red
            else f"All {n} homes are safe" if level == "green"
            else f"{len(short)} of {n} homes short of food, water or medicine" if short
            else f"{counts['green']} of {n} homes confirmed safe so far")
        score[key] = (len(red) > 0, sum(max(h.urgency, 70) for h in red) + sum(h.urgency for h in short), sum(h.people for h in red)) if level in ("red", "orange") else (False, 0, 0)
        found.append({"id": key, "name": title, "homes": [h.number for h in homes], "level": level, "why": why, "worst": False, "counts": counts})
    worst = max(found, key=lambda a: score[a["id"]])
    worst["worst"] = score[worst["id"]][1] > 0
    return found
