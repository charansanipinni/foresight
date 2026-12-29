"""The speaking voice: ElevenLabs when its key is set, Sarvam when it is not or when ElevenLabs fails."""

import asyncio
import hashlib
import logging
import time

import httpx

from app import limits, sarvam
from app.config import settings

log = logging.getLogger("safeah")
URL = "https://api.elevenlabs.io/v1/text-to-speech/"
REST = 60  # after a failure, seconds before ElevenLabs is tried again
_client = httpx.AsyncClient(timeout=12, limits=httpx.Limits(keepalive_expiry=120))
_rest_until = 0.0
_gate = asyncio.Semaphore(2)  # the plan refuses more at the same time


def enabled() -> bool:
    return bool(settings.elevenlabs_api_key) or sarvam.enabled()


async def speak(text: str, lang: str) -> bytes:
    global _rest_until
    if settings.elevenlabs_api_key:
        voice = settings.voice_te if lang == "te" else settings.voice_en
        kept = kept_at(voice, lang, text)
        if kept.is_file():
            return kept.read_bytes()
        if limits.left("voice", settings.voice_letters_a_day) < len(text):
            log.info("Today's ElevenLabs allowance is used. Sarvam speaks.")
        elif time.monotonic() >= _rest_until:
            try:
                return await eleven(text, lang, voice)
            except httpx.HTTPStatusError as error:  # never log the request: its headers hold the key
                log.warning("ElevenLabs: error %s. Sarvam speaks for a minute.", error.response.status_code)
            except httpx.HTTPError as error:
                log.warning("ElevenLabs: %s. Sarvam speaks for a minute.", type(error).__name__)
            _rest_until = time.monotonic() + REST
    if not sarvam.enabled():
        raise sarvam.ProviderError("No voice service is available")
    return await sarvam.speak(text, lang)


def made(text: str, lang: str) -> bool:
    voice = settings.voice_te if lang == "te" else settings.voice_en
    return bool(settings.elevenlabs_api_key) and kept_at(voice, lang, text).is_file()


def kept_at(voice: str, lang: str, text: str):
    """Every line made so far is kept, so repeated lines are instant and cost no credits."""
    name = hashlib.sha256(f"{settings.elevenlabs_model}|{voice}|{lang}|{text}".encode()).hexdigest()[:32]
    return sarvam.SPOKEN / f"{name}.mp3"


async def eleven(text: str, lang: str, voice: str, count: bool = True) -> bytes:
    began = time.monotonic()
    for again in (True, True, False):
        async with _gate:
            response = await _client.post(URL + voice, params={"output_format": "mp3_44100_64"},
                                          headers={"xi-api-key": settings.elevenlabs_api_key},
                                          json={"text": text[:2500], "model_id": settings.elevenlabs_model, "language_code": lang})
        if response.status_code != 429 or not again:
            break
        await asyncio.sleep(.4)  # busy for a moment: better a short wait than another voice in the middle of a call
    response.raise_for_status()
    if count:
        limits.use("voice", len(text))
    log.info("ElevenLabs voice %.1fs, %d letters", time.monotonic() - began, len(text))
    kept = kept_at(voice, lang, text)
    kept.parent.mkdir(exist_ok=True)
    half = kept.with_suffix(f".{time.monotonic_ns()}")
    half.write_bytes(response.content)
    half.replace(kept)
    return response.content
