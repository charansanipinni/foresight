"""Whole calls with recorded speech, through the running parts a phone uses: hearing, understanding, rules and voice.

python check_call.py            the calls. The caller's sentences are recorded once with ElevenLabs and kept in samples/.
python check_call.py --lines 8  turns a few fixed lines back into text, to hear if the recordings say the right words.
Uses its own database and port, so a running Foresight is not disturbed."""
import array
import asyncio
import difflib
import io
import json
import os
import random
import re
import sys
import time
import wave
from pathlib import Path

os.environ["DATABASE"], os.environ["PORT"], os.environ["TUNNEL"], os.environ["PUBLIC_URL"] = "check.db", "8020", "0", ""

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from websockets.asyncio.client import connect  # noqa: E402

from app import lines, sarvam, voice  # noqa: E402
from app.config import settings  # noqa: E402

BASE, SAMPLES = "127.0.0.1:8020", Path("samples")
PAUSE = .8  # the phone waits this long after the last word before it sends
# (home, language, sentences). Homes 1 to 12 are in app/world.py.
CALLS = [
    ("dry", "te", ["మేము అందరం సేఫ్ అండి", "బియ్యం ఉంది కానీ తాగే నీళ్ళు అయిపోయాయి", "ఎవరు మాట్లాడేది"]),
    ("low", "te", ["అందరం బాగానే ఉన్నాం", "షాపు వదిలి రాలేను"]),
    ("dry", "en", ["hello, who is speaking", "we are all fine here", "we have rice but the tablets are over"]),
    ("dry", "en noisy", ["we are all fine here", "will the current go off tonight", "yes we have enough food"]),  # with the sound of a fan
]


def fan(pcm: bytes) -> bytes:
    """The same words beside a loud fan: noise about 10 dB under the voice."""
    x = array.array("h", pcm)
    loud, low = (sum(v * v for v in x) / max(1, len(x))) ** .5, 0
    out = array.array("h")
    for v in x:
        low = low * .7 + random.gauss(0, 1) * .3
        out.append(max(-32768, min(32767, int(v + low * loud * .75))))
    return out.tobytes()


async def said(text: str, lang: str, noisy: bool = False) -> bytes:
    """The caller's sentence as a phone would send it."""
    SAMPLES.mkdir(exist_ok=True)
    kept = SAMPLES / (re.sub(r"\W+", "_", text)[:60] + ".pcm")
    if not kept.is_file():
        async with httpx.AsyncClient(timeout=30) as web:
            r = await web.post(voice.URL + settings.voice_en, params={"output_format": "pcm_16000"}, headers={"xi-api-key": settings.elevenlabs_api_key},
                               json={"text": text, "model_id": settings.elevenlabs_model, "language_code": lang})
        r.raise_for_status()
        kept.write_bytes(r.content)
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000), w.writeframes((fan if noisy else bytes)(kept.read_bytes() + b"\0" * int(32000 * PAUSE)))
    return out.getvalue()


async def call(web: httpx.AsyncClient, kind: str, lang: str, sentences: list[str], times: list[float]) -> None:
    from app import main
    lang, noisy = lang.split()[0], "noisy" in lang
    key = (await web.post("/api/drills")).json()["key"]
    d = main.engine.drills[key]
    h = next(h for h in d.homes if h.low == (kind == "low") and h.lang == lang and h.line != "none" and h.second)
    print(f"\nCall to {h.name}, {'near the sea' if h.low else 'inland'}, {lang}{', noisy room' if noisy else ''}")
    got: asyncio.Queue = asyncio.Queue()
    async with connect(f"ws://{BASE}/ws/home/{h.token}", max_size=None) as phone:
        async def listen():
            async for raw in phone:
                m = json.loads(raw)
                if m["type"] == "keep":
                    await web.get(f"/api/person/{h.token}/line/{m['id']}", params={"lang": m["lang"]})
                    await phone.send(f"kept {m['id']}")
                elif m["type"] == "say":
                    got.put_nowait((time.monotonic(), m))
        ear = asyncio.create_task(listen())
        await web.post(f"/api/person/{h.token}/arm", json={"lang": lang, "talk": True})
        await asyncio.sleep(3)
        await web.post(f"/api/person/{h.token}/call")
        await web.post(f"/api/person/{h.token}/answered")

        async def turn(since: float | None) -> None:
            first, words = None, []
            while True:
                try:
                    at, m = await asyncio.wait_for(got.get(), 15 if first is None else 6)
                except TimeoutError:
                    break
                first = first or at
                words.append(m["text"])
                if not m["more"]:
                    break
            if since is not None:
                times.append((first or since + 15) - since + PAUSE)
            print(f"  Foresight{f' after {times[-1]:.1f}s' if since is not None else ''}: {' '.join(words) or 'NOTHING'}")
        await turn(None)
        for text in sentences:
            sound = await said(text, lang, noisy)
            while not got.empty():
                got.get_nowait()
            began = time.monotonic()
            r = await web.post(f"/api/person/{h.token}/audio", content=sound)
            print(f"  They said:  {text}\n  It heard:   {r.json().get('heard', r.text)}  [{h.lines and next((s.meant for s in reversed(h.lines) if s.who == h.name), '')}]")
            await turn(began)
        print(f"  In the end: {h.status.value} {h.need} {h.reason}")
        ear.cancel()
    await web.delete(f"/api/drills/{key}")


async def calls() -> None:
    server = uvicorn.Server(uvicorn.Config("app.main:app", port=8020, log_level="warning"))
    running, times = asyncio.create_task(server.serve()), []
    while not server.started:
        await asyncio.sleep(.1)
    async with httpx.AsyncClient(base_url=f"http://{BASE}", timeout=40) as web:
        for one in CALLS:
            await call(web, *one, times)
    server.should_exit = True
    await running
    times.sort()
    print(f"\nFrom their last word to the first sound: middle {times[len(times) // 2]:.1f}s, slowest {times[-1]:.1f}s, {len(times)} replies.")


async def check_lines(n: int) -> None:
    good, plain = 0, lambda t: re.sub(r"[^\w]+", "", t.lower())
    texts = [(lang, t) for lang in ("te", "en") for t in lines.fixed(lang) if voice.made(t, lang)]
    for lang, text in texts[:: max(1, len(texts) // n)][:n]:
        sound = await voice.speak(text, lang)
        r = await sarvam._call("speech to text", sarvam.client().speech_to_text.transcribe(
            file=("line.mp3", sound, "audio/mpeg"), model="saaras:v4", mode="codemix", language_code=sarvam.CODES[lang], input_audio_codec="mp3"))
        same = difflib.SequenceMatcher(None, plain(text), plain(r.transcript or "")).ratio()
        good += same > .7
        print(f"{same:.0%} [{lang}] {text}\n       {r.transcript}")
    print(f"{good} of {n} say the right words")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if not (sarvam.enabled() and settings.elevenlabs_api_key):
        sys.exit("Both keys are needed in .env")
    asyncio.run(check_lines(int(sys.argv[sys.argv.index("--lines") + 1])) if "--lines" in sys.argv else calls())
