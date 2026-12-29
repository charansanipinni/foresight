"""Speaks one short line with ElevenLabs and says how long it took. Never prints the key."""
import asyncio
import sys
import time

import httpx

from app import voice
from app.config import settings

LINE = "మంచిది. మీరు క్షేమంగా ఉన్నారని రాసుకున్నాను."


async def main() -> None:
    if not settings.elevenlabs_api_key:
        sys.exit("ELEVENLABS_API_KEY is empty in .env")
    for name in ([settings.voice_te] if len(sys.argv) < 2 else sys.argv[1:]):
        began = time.monotonic()
        try:
            sound = await voice.eleven(LINE, "te", name)
        except httpx.HTTPStatusError as error:
            detail = error.response.json().get("detail", {})
            sys.exit(f"ElevenLabs refused: {error.response.status_code} {detail.get('status', '') if isinstance(detail, dict) else detail}")
        except httpx.HTTPError as error:
            sys.exit(f"Could not reach ElevenLabs: {type(error).__name__}")
        print(f"{name}: works, {len(sound) // 1024} KB in {time.monotonic() - began:.1f} seconds, model {settings.elevenlabs_model}")


asyncio.run(main())
