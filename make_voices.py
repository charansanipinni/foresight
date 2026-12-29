"""Makes every fixed line in advance with ElevenLabs, so a live call never waits for them. Lines already made are skipped.

python make_voices.py --count   says how many letters it would use, and makes nothing."""
import asyncio
import sys

import httpx

from app import lines, voice
from app.config import settings
from app.world import colony


def wanted() -> list[tuple[str, str]]:
    texts = []
    for lang in ("te", "en"):
        texts += [(lang, t) for t in [lines.line("moment", lang), *lines.fixed(lang)]]
        texts += [(lang, lines.line("ask", lang, True, name=h.name)) for h in colony().homes if h.line != "none"]
        texts += [(lang, lines.line("answer", lang, True, answer={"te": te, "en": en})) for options in lines.ANSWERS.values() for te, en in options]
    return [(lang, t) for lang, t in dict.fromkeys(texts) if not voice.made(t, lang)]


async def main() -> None:
    if not settings.elevenlabs_api_key:
        sys.exit("ELEVENLABS_API_KEY is empty in .env")
    todo = wanted()
    print(f"{len(todo)} lines to make, {sum(len(t) for _, t in todo)} letters")
    if "--count" in sys.argv:
        return
    failed, gate = 0, asyncio.Semaphore(2)

    async def make(lang: str, text: str) -> None:
        nonlocal failed
        async with gate:
            for wait in (2, 6, 0):
                try:
                    await voice.eleven(text, lang, settings.voice_te if lang == "te" else settings.voice_en, count=False)
                    return
                except httpx.HTTPError as error:
                    code = getattr(getattr(error, "response", None), "status_code", type(error).__name__)
                    if code in (401, 402, 403):
                        sys.exit(f"ElevenLabs refused: {code}")
                    await asyncio.sleep(wait)
            failed += 1
            print("Could not make one line:", code)
    await asyncio.gather(*(make(*one) for one in todo))
    print(f"Done. {len(todo) - failed} made, {failed} failed.")


if __name__ == "__main__":
    asyncio.run(main())
