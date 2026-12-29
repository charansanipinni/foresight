"""Thin wrapper around Sarvam's SDK. The key never leaves the server."""

import asyncio
import base64
import hashlib
import json
import logging
import re
import time
from collections import deque
from pathlib import Path

import httpx
from sarvamai import AsyncSarvamAI
from sarvamai.core.api_error import ApiError

from app.config import settings

log = logging.getLogger("safeah")
CODES = {"te": "te-IN", "hi": "hi-IN", "en": "en-IN"}
VOICES = {
    "te": "kavitha_te_conversation",
    "hi": "shreya_hi_conversational",
    "en": "simran_en_conversation",
}

KEYTERMS = ["Foresight", "పక్కింటి", "neighbour", "safe", "help", "shelter", "cyclone", "తుఫాను", "షెల్టర్", "సేఫ్", "ఊపిరి", "సహాయం", "inhaler"]


def model_of(speaker: str) -> str:
    return "bulbul:v4-flash" if "_" in speaker else "bulbul:v3"


class ProviderError(Exception):
    pass


_client: AsyncSarvamAI | None = None


def enabled() -> bool:
    return bool(settings.sarvam_api_key)


def client() -> AsyncSarvamAI:
    global _client
    if _client is None:
        # Keep the connection open between turns. Opening a new one each time costs a moment.
        _client = AsyncSarvamAI(api_subscription_key=settings.sarvam_api_key, httpx_client=httpx.AsyncClient(
            timeout=20, follow_redirects=True, limits=httpx.Limits(keepalive_expiry=120)))
    return _client


async def _call(what: str, request):
    try:
        return await request
    except ApiError as error:
        reason = {401: "key rejected", 402: "credits finished", 403: "key rejected",
                  429: "too many requests"}.get(error.status_code, f"error {error.status_code}")
        raise ProviderError(f"Sarvam {what}: {reason}") from error
    except Exception as error:  # network, timeout
        raise ProviderError(f"Sarvam {what}: {type(error).__name__}") from error


async def listen(wav: bytes, lang: str) -> str:
    response = await _call("speech to text", client().speech_to_text.transcribe(
        file=("speech.wav", wav, "audio/wav"), model="saaras:v4", mode="transcribe",
        language_code=CODES[lang], input_audio_codec="wav", keyterms=KEYTERMS))
    return (response.transcript or "").strip()


async def hear(wav: bytes, lang: str) -> tuple[str, str]:
    """What was said, and in which language. People switch between Telugu and English in one call."""
    async def once(code: str):
        return await _call("speech to text", client().speech_to_text.transcribe(
            file=("speech.wav", wav, "audio/wav"), model="saaras:v4", mode="codemix",
            language_code=code, input_audio_codec="wav", keyterms=KEYTERMS))
    response = await once("unknown")
    found = (response.language_code or "")[:2]
    if found not in ("te", "en"):  # a short word can sound like any language
        response, found = await once(CODES[lang]), lang
    return (response.transcript or "").strip(), found


SLOW = 1.5  # most lines take under a second; a few take 4 to 6


async def _hedged(request):
    """If a line is slow, ask a second time and use whichever answer comes first."""
    tries = [asyncio.create_task(request())]
    try:
        done, _ = await asyncio.wait(tries, timeout=SLOW)
        if not done:
            tries.append(asyncio.create_task(request()))
        waiting = set(tries)
        while True:
            done, waiting = await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
            good = [task for task in done if not task.exception()]
            if good or not waiting:
                return (good or list(done))[0].result()
    finally:
        for task in tries:
            task.cancel()


# How fast people really talk. At 1.0 the Telugu voice says about 108 words a minute, which is slow.
PACE = {"te": 1.25, "hi": 1.15, "en": 1.1}
SPOKEN = Path("voices")  # every line made so far, so repeated lines are instant and cost nothing


async def speak(text: str, lang: str, speaker: str = "") -> bytes:
    speaker = speaker or VOICES[lang]
    kept = SPOKEN / (hashlib.sha256(f"{speaker}|{lang}|{PACE[lang]}|{text}".encode()).hexdigest()[:32] + ".mp3")
    if kept.is_file():
        return kept.read_bytes()
    response = await _hedged(lambda: _call("text to speech", client().text_to_speech.convert(
        text=text[:2500], temperature=0.7, pace=PACE[lang], language_code=CODES[lang], speaker=speaker,
        model=model_of(speaker), output_audio_codec="mp3", enable_preprocessing=True)))
    audio = b"".join(base64.b64decode(part) for part in response.audios)
    if audio:
        SPOKEN.mkdir(exist_ok=True)
        half = kept.with_suffix(f".{time.monotonic_ns()}")
        half.write_bytes(audio)
        half.replace(kept)
    return audio


_recent: deque[float] = deque()
CHAT_PER_MINUTE = 55  # Sarvam allows 60 for the whole account


async def _wait_for_turn() -> None:
    while True:
        now = time.monotonic()
        while _recent and now - _recent[0] > 60:
            _recent.popleft()
        if len(_recent) < CHAT_PER_MINUTE:
            _recent.append(now)
            return
        await asyncio.sleep(60 - (now - _recent[0]) + 0.05)


async def think(system: str, user: str, schema: dict) -> dict:
    """Now and then the model runs on without end, so an answer is kept short and an unreadable one is asked for again."""
    room = 330 if "reply" in schema["properties"] else 700
    for temperature in (0.2, 0.6):
        text = await _think(system, user, schema, temperature, room)
        try:
            return json.loads(text)
        except (TypeError, ValueError):
            log.warning("AI answer unreadable, %d letters", len(text or ""))
    found = dict(re.findall(r'"(\w+)"\s*:\s*"([^"]*)"', text or ""))  # use the fields that did arrive
    if "status" in found and "reply" in schema["properties"]:
        return {k: v for k, v in found.items() if k in schema["properties"]}
    raise ProviderError("Sarvam chat: unreadable answer")


async def _think(system: str, user: str, schema: dict, temperature: float, room: int) -> str:
    # Without this line it sometimes prints blank lines until the limit, in place of the answer.
    shape = "\nAnswer with one JSON object on one line and nothing else, with these keys in this order: " + ", ".join(schema["properties"])
    await _wait_for_turn()
    began = time.monotonic()
    response = await _call("chat", client().chat.completions(
        model=settings.chat_model, temperature=temperature, max_tokens=room, reasoning_effort=None,
        messages=[{"role": "system", "content": system + shape}, {"role": "user", "content": user}],
        response_format={"type": "json_schema",
                         "json_schema": {"name": "answer", "schema": schema, "strict": True}}))
    log.info("AI answer %.1fs", time.monotonic() - began)
    return response.choices[0].message.content if response.choices else ""
