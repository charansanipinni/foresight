# Foresight

**"Safe ah?"** One question to every home before a cyclone, in Telugu or English, by voice or keypad.

A government warning tells people what to do. Foresight asks each home if they could do it, and finds a volunteer for the ones who could not.

Department: Real Time Governance, Andhra Pradesh. Built for AGENTRON 2026.

## What it does

1. The officer starts a check. First a practice warning vibrates every phone. After a gap the officer picks (1 minute, 30 or 10 seconds) the calls begin.
2. The agent asks "Safe ah?". People answer by speaking, or press 1 (safe) or 2 (help).
3. No answer: it calls three times. Then it asks the first and the second neighbour the home named when it registered. If neither knows, a volunteer goes to the door.
4. Homes with no phone are registered under a neighbour, who is asked about them.
5. People who need help are ranked by urgency and matched to the nearest volunteer whose vehicle can do the job.
6. If a volunteer drops out, another is asked straight away. A more urgent home can take the volunteer of a less urgent one.
7. Homes the sea can reach are asked to move to the shelter. If they say no, Foresight asks why, once. No vehicle or somebody who cannot walk: it sends a volunteer. Animals, theft or another reason: it goes to the officer word for word.
8. The officer's answer is spoken to every home that gave the same reason. A second no is final and respected.
9. Leaving home does not count as safe. A home that left is safe only when somebody confirms they reached the shelter. One relative, chosen by the person, can watch a page that shows this.
10. The officer can ask by voice or typing, "Who is still stuck?", and hears an answer built from the live list.
11. The officer sees every home live as safe, needs help, on the way, staying or not reached, can change any of them, and can print the list.
12. Friends can join a drill as a home: they scan one code, their phone page rings, and they talk to Foresight hands-free. They can interrupt, ask who it is, or change their mind. This is a web call, not a phone call.
13. A home registers with its language, health needs, two trusted neighbours and consent. In the drill, friends can add their own home, which is deleted with the drill.
14. Four or more homes silent at once: it says the network may be down and sends volunteers to the homes at most risk first. When the network returns it calls the silent homes again.
15. A volunteer can report somebody in trouble, even a home that is not on the list.

## Rules it never breaks

- Silence is never counted as safe. Only a person can mark a home safe.
- AI understands what people say and words short replies. It never decides. Its replies are checked first, and promises are removed. Urgency and matching are plain rules in `app/world.py` and `app/engine.py`.
- Every call says it is a drill and an AI assistant. The alarm is our own sound, not the official alert.
- It never promises anything by itself. Only the officer can say a shed or a patrol exists.
- Neighbours, volunteers and family never see health notes.

## Run it

Windows: double-click `start.bat`. Anywhere else (Python 3.12 or newer):

```
pip install -r requirements.txt
cp .env.example .env        # put your Sarvam key in .env, never in the code
uvicorn app.main:app
```

Open the address it shows (`start.bat` opens http://127.0.0.1:8010, plain uvicorn uses port 8000) and press **Start a practice drill**. **Connect phones** opens home mode, the keypad phone and the volunteer page. Everyone you do not play answers from a script. `start-phones.bat` adds a public link so real phones can join. Friends open the link and type the 4-digit code, or scan it. The link works only while the laptop is awake, so the app stops Windows from falling asleep by itself. Closing the lid still stops it. The address changes at each start and can need up to 15 minutes before it opens, so start early; **Connect phones** says when it is ready. Only the laptop can start a drill, wrong codes are limited, and speaking and listening have a daily allowance (see `app/config.py`).

Speaking: add `ELEVENLABS_API_KEY` to `.env` for the ElevenLabs voice. If it is missing or fails, the Sarvam voice speaks. `python voice_check.py` tests it with one short line.

Without a key the app still works with keys 1 and 2. With the Sarvam key, Sarvam does speech to text, understanding and the Telugu and English voices.

Speed: short, plain answers skip the AI, common replies are made before the call starts, and the log shows the delay of every reply (`REPLY after ... ms`).

Vibration works in Android browsers. iPhones do not allow it, so they get the sound and the full-screen message.

## How it is built

| File | Job |
|---|---|
| `app/engine.py` | The check: alarm, question, neighbour, urgency, volunteers |
| `app/ears.py` | Turns what was said into safe, help or unclear (Sarvam, with simple rules as backup) |
| `app/lines.py` | Everything the agent says, in Telugu and English |
| `app/world.py` | The sample colony, needs, urgency points and vehicles |
| `app/desk.py` | Answers the officer's questions from the live list |
| `app/voice.py` | The speaking voice: ElevenLabs, with Sarvam as backup |
| `app/tunnel.py`, `app/limits.py` | The friends' link and the daily voice allowance |
| `app/sarvam.py` | Speech to text, text to speech and chat |
| `app/static/` | The screens: plain HTML, CSS and JavaScript |

Tests: `pip install -r requirements-dev.txt`, then `pytest`.

## What is not real yet

- No phone number is collected. A real service would get numbers from people who register themselves, from secretariat staff, or from a government list if the government approves.
- The colony, people, volunteers and travel times are samples.
- The warning is our own practice message. Only the authorities can send a real cell broadcast.
- The keypad phone is on screen. It uses the real engine, but no phone network. Real calls need a telecom provider.
- The family update is a private web page. No SMS or WhatsApp message is sent.
- The shelter, the shed and the police patrol are sample answers. A real officer must check them before choosing.
- An ordinary phone cannot be forced to pick up. Home mode is a page the owner turns on, on any spare phone or tablet.
- It is a prototype for drills, not an emergency service. In a real emergency call 112.

## What is stored

Drills are kept in a local file, `safeah.db`, until the officer deletes them. Sound is sent to Sarvam to be understood and is not saved by the app. What the agent says is sent to ElevenLabs or Sarvam to be spoken, and the finished sound is kept in `voices/` so it is not made twice.

## On a weak signal

- Before the call, the phone downloads the lines Foresight is likely to say, so they play at once.
- Speech is sent at a quarter of the usual size (64 kbit/s, or 32 on a weak signal), and tried again if it does not arrive.
- If speech still cannot get through, the keys open. One key press is a few bytes and is sent again until it arrives.
- With no signal at all nothing can arrive. The phone keeps trying, Foresight counts the home as silent, and a person goes to the door.

## Checks

| Command | What it checks |
|---|---|
| `pytest` | The rules, without internet |
| `python check_replies.py --all` | 41 real sentences through the live AI |
| `python make_voices.py` | Makes all fixed lines in advance, so replies do not wait for the voice service |
| `python check_call.py` | A whole call with recorded speech: what was heard, what was answered, how long it took |
