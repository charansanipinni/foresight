"""A daily allowance, so a public link can never use up the paid voice credits."""

import sqlite3
import time

from app.config import settings

_db = None


def _open() -> sqlite3.Connection:
    global _db
    if _db is None:
        _db = sqlite3.connect(settings.database, check_same_thread=False)
        _db.execute("CREATE TABLE IF NOT EXISTS used (day TEXT, what TEXT, n INTEGER, PRIMARY KEY (day, what))")
        _db.execute("CREATE TABLE IF NOT EXISTS kept (what TEXT PRIMARY KEY, value TEXT)")
    return _db


def left(what: str, allowed: int) -> int:
    row = _open().execute("SELECT n FROM used WHERE day = ? AND what = ?", (time.strftime("%Y-%m-%d"), what)).fetchone()
    return allowed - (row[0] if row else 0)


def use(what: str, n: int) -> None:
    with _open() as db:
        db.execute("INSERT INTO used VALUES (?, ?, ?) ON CONFLICT (day, what) DO UPDATE SET n = n + excluded.n",
                   (time.strftime("%Y-%m-%d"), what, n))


def kept(what: str, make) -> str:
    """A small value that stays the same after a restart, such as the friends' code."""
    row = _open().execute("SELECT value FROM kept WHERE what = ?", (what,)).fetchone()
    if row:
        return row[0]
    value = make()
    with _open() as db:
        db.execute("INSERT INTO kept VALUES (?, ?)", (what, value))
    return value
