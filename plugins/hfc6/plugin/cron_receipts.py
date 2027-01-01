"""Bounded native Cron receipt store; no Hermes writes, raw report or credentials."""

from __future__ import annotations
from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
import sqlite3
import stat
import uuid
from pathlib import Path

LIMIT = 4096


def digest(*values: str) -> str:
    return hashlib.sha256(
        json.dumps(values, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Route:
    execution: str
    profile: str
    chat: str
    thread: str
    app: str
    domain: str
    content: str

    def __post_init__(self):
        if any(not isinstance(v, str) or len(v) > 32768 for v in vars(self).values()):
            raise ValueError("invalid route")
        if not all(
            (
                self.execution,
                self.profile,
                self.chat,
                self.app,
                self.domain,
                self.content,
            )
        ):
            raise ValueError("unbound route")

    @property
    def key(self):
        # Route first, so changed bot/content on a retry cannot start a second write.
        return digest(self.execution, self.profile, self.chat, self.thread)

    @property
    def fingerprint(self):
        return digest(self.app, self.domain, self.content)


@dataclass(frozen=True)
class Decision:
    state: str  # fresh, pending, confirmed, conflict, absent, unavailable, capacity
    nonce: str = ""
    message_id: str = ""


@contextmanager
def _db(home: Path, create: bool):
    if os.name != "posix":
        raise OSError("unsupported secure receipt storage")
    folder = home / "hfc6-display"
    if create:
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            pass
    st = folder.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise OSError("unsafe receipt directory")
    path = folder / "cron-receipts.sqlite"
    flags = os.O_CREAT | os.O_RDWR if create else os.O_RDONLY
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        st = os.fstat(fd)
        if (
            not stat.S_ISREG(st.st_mode)
            or st.st_nlink != 1
            or st.st_uid != os.getuid()
            or st.st_mode & 0o077
        ):
            raise OSError("unsafe receipt file")
    finally:
        os.close(fd)
    if create:
        with closing(sqlite3.connect(path, timeout=0.25)) as db:
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS cron_receipts (route TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, nonce TEXT NOT NULL, message_id TEXT NOT NULL)"
                )
            yield db
    else:
        with closing(
            sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.25)
        ) as db:
            yield db


def _decision(row, route):
    if row is None:
        return Decision("absent")
    fp, nonce, mid = row
    if fp != route.fingerprint:
        return Decision("conflict")
    try:
        if str(uuid.UUID(nonce)) != nonce or not isinstance(mid, str):
            return Decision("unavailable")
    except (ValueError, TypeError, AttributeError):
        return Decision("unavailable")
    if mid and (not mid.startswith("om_") or len(mid) > 256):
        return Decision("unavailable")
    return Decision("confirmed" if mid else "pending", nonce, mid)


def reserve(home: Path, route: Route) -> Decision:
    # Commit BEFORE network; an unknown/confirmed row never authorizes another write.
    try:
        with _db(home, True) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT fingerprint,nonce,message_id FROM cron_receipts WHERE route=?",
                (route.key,),
            ).fetchone()
            if row is not None:
                return _decision(row, route)
            if db.execute("SELECT COUNT(*) FROM cron_receipts").fetchone()[0] >= LIMIT:
                return Decision("capacity")
            nonce = str(uuid.uuid4())
            db.execute(
                "INSERT INTO cron_receipts VALUES(?,?,?,?)",
                (route.key, route.fingerprint, nonce, ""),
            )
            return Decision("fresh", nonce)
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return Decision("unavailable")


def lookup(home: Path, route: Route) -> Decision:
    # Distinguish a missing database from an existing one we cannot safely
    # inspect. A missing database is not a prior write receipt.
    try:
        (home / "hfc6-display" / "cron-receipts.sqlite").lstat()
    except FileNotFoundError:
        return Decision("absent")
    except OSError:
        return Decision("unavailable")
    try:
        with _db(home, False) as db:
            return _decision(
                db.execute(
                    "SELECT fingerprint,nonce,message_id FROM cron_receipts WHERE route=?",
                    (route.key,),
                ).fetchone(),
                route,
            )
    except FileNotFoundError:
        return Decision("unavailable")
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return Decision("unavailable")


def confirm(home: Path, route: Route, nonce: str, mid: str) -> bool:
    if not isinstance(mid, str) or not mid.startswith("om_") or len(mid) > 256:
        return False
    try:
        with _db(home, True) as db, db:
            db.execute("BEGIN IMMEDIATE")
            r = db.execute(
                "UPDATE cron_receipts SET message_id=? WHERE route=? AND fingerprint=? AND nonce=? AND message_id IN ('',?)",
                (mid, route.key, route.fingerprint, nonce, mid),
            )
            return r.rowcount == 1
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return False


def discard_proven_rejected(home: Path, route: Route, nonce: str) -> bool:
    """Call only after a definite rejection before any external write, never on uncertainty."""
    try:
        with _db(home, True) as db, db:
            db.execute("BEGIN IMMEDIATE")
            r = db.execute(
                "DELETE FROM cron_receipts WHERE route=? AND fingerprint=? AND nonce=? AND message_id=''",
                (route.key, route.fingerprint, nonce),
            )
            return r.rowcount == 1
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return False
