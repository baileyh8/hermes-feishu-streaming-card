"""Compatibility reader for Hermes replays that carry no explicit obligation identity.

This is the only legacy host database query. A schema change cannot authorize a
write. Caller must still match the original route, timestamps and payload.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
import os
import sqlite3
import stat


@dataclass(frozen=True, repr=False)
class Claim:
    oid: str
    session: str
    created: float


def read_claim(home, profile, chat, thread, content, started, matches):
    if os.name != "posix":
        return None
    try:
        pid = os.getpid()
        start = started(pid)
        ledger = home / "state.db"
        if start is None or not stat.S_ISREG(ledger.lstat().st_mode):
            return None
        with closing(sqlite3.connect(ledger.as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("SELECT type FROM sqlite_master WHERE name='delivery_obligations'").fetchone() != ("table",):
                return None
            rows = db.execute("""
                SELECT obligation_id, session_key, owner_started_at, created_at
                FROM delivery_obligations
                WHERE platform='feishu' AND adapter_profile=? AND state='attempting'
                  AND attempts>0 AND owner_pid=? AND chat_id=? AND IFNULL(thread_id,'')=?
                  AND content=? LIMIT 2""", (profile, pid, chat, thread, content)).fetchall()
        if len(rows) != 1:
            return None
        oid, session, recorded, created = rows[0]
        if (isinstance(oid, str) and oid and isinstance(session, str) and session
                and recorded is not None and matches(recorded, start)):
            return Claim(oid, session, created)
    except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, ImportError, OverflowError):
        pass
    return None
