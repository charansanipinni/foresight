"""Rings a phone while its page is closed, with a web notification. The person asked for it on that phone.

It is a notification from the browser, not a call through the phone network. Tapping it opens the call.
"""

import asyncio
import base64
import json
import logging
import re

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid02
from pywebpush import WebPushException, webpush

from app import limits
from app.config import settings

log = logging.getLogger("safeah")
# Only the browsers' own notification services, so nobody can make this laptop call another address.
SERVICES = r"https://(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|(web\.)?push\.apple\.com|([a-z0-9-]+\.)*notify\.windows\.com)/"


def _new_key() -> str:
    key = Vapid02()
    key.generate_keys()
    return base64.urlsafe_b64encode(key.private_key.private_numbers().private_value.to_bytes(32, "big")).decode().rstrip("=")


def _key() -> Vapid02:
    return Vapid02.from_raw(limits.kept("push", _new_key).encode())


def public_key() -> str:
    raw = _key().public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def allowed(endpoint: str) -> bool:
    return bool(re.match(SERVICES, endpoint))


async def send(phone: dict, title: str, text: str, path: str) -> bool:
    """False when this phone does not want notifications any more."""
    body = json.dumps({"title": title, "text": text, "url": f"{settings.public_url.rstrip('/')}{path}"})
    try:
        await asyncio.to_thread(webpush, phone, body, vapid_private_key=_key(), vapid_claims={"sub": "mailto:foresight-drill@example.com"},
                                ttl=30, headers={"Urgency": "high"}, timeout=8)
        log.info("PUSH sent")
    except WebPushException as error:
        code = error.response.status_code if error.response is not None else 0
        log.warning("PUSH failed: %s", code or type(error).__name__)
        return code not in (404, 410)
    except Exception as error:  # no internet: the call itself goes on
        log.warning("PUSH failed: %s", type(error).__name__)
    return True
