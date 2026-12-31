"""Short-lived Feishu write identities. Never claim, settle or replay a Hermes turn."""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import time
from typing import Callable, Iterator
from uuid import UUID

from .recovery import Claim, read_claim
from .delivery import Owner, digest, valid_entity
from .facts import Facts, MAX_FACT_BYTES

TTL = 1800
LIMIT = 256


@dataclass(frozen=True, repr=False)
class Write:
    owner: Owner
    target: str
    nonce: str
    payload_hash: bytes
    seconds: int = 0
    facts: Facts | None = None
    style: dict | None = None
    entity: tuple[str, int, bool] | None = None

    @property
    def stamp(self) -> bytes:
        # Preserve the a2 table and its 32-byte untimed digest. Timed cards
        # bind a version and the frozen footer value into the same fingerprint.
        if self.entity is not None and (self.style is None or not self.target.startswith("om_")
                                        or not valid_entity(self.entity)):
            raise ValueError("invalid CardKit binding")
        if self.style is not None:
            record = [self.style, self.entity] if self.entity else self.style
            style = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            if len(style) > 4096:
                raise ValueError("oversized style")
            return ((b"t4" if self.entity else b"t3") + self.seconds.to_bytes(4, "big") + self.payload_hash
                    + len(style).to_bytes(2, "big") + style + (self.facts.dump() if self.facts else b""))
        if self.facts is not None:
            return b"t2" + self.seconds.to_bytes(4, "big") + self.payload_hash + self.facts.dump()
        if not self.seconds:
            return self.payload_hash
        return b"t1" + self.seconds.to_bytes(4, "big") + self.payload_hash


def _fingerprint(*parts: str) -> str:
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


@contextmanager
def _receipts(home: Path, *, readonly: bool = False) -> Iterator[sqlite3.Connection]:
    """A bounded display cache, separate from Hermes, no answer text or access tokens."""
    folder = home / "hfc6-display"
    if not readonly:
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            pass
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise OSError("unsafe display cache")
    file = folder / "receipts.sqlite"
    mode = os.O_RDONLY if readonly else os.O_CREAT | os.O_RDWR
    fd = os.open(file, mode | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise OSError("unsafe receipt database")
    finally:
        os.close(fd)
    if readonly:
        with closing(sqlite3.connect(file.as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
            yield db
        return
    with closing(sqlite3.connect(file, timeout=0.25)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS receipts (
            oid TEXT PRIMARY KEY, created REAL NOT NULL, route TEXT NOT NULL, incoming TEXT NOT NULL,
            anchor TEXT NOT NULL, target TEXT NOT NULL, nonce TEXT NOT NULL, payload BLOB NOT NULL)""")
        yield db


def remember(home: Path, oid: str, profile: str, write: Write) -> bool:
    """Save before the wire. The cache cannot change the contents of an outstanding write."""
    if os.name != "posix":
        return False
    if (type(write.seconds) is not int or not 0 <= write.seconds < 2**32
            or not isinstance(write.payload_hash, bytes) or len(write.payload_hash) != 32):
        return False
    owner = write.owner
    now = time.time()
    try:
        stamp = write.stamp
        with _receipts(home) as db:
            db.execute("DELETE FROM receipts WHERE created <= ?", (now - TTL,))
            route = _fingerprint(oid, owner.app, profile, owner.chat, owner.thread, owner.session,
                                 owner.incoming, owner.anchor, write.target, write.nonce, stamp.hex())
            values = (route, owner.incoming, owner.anchor, write.target, write.nonce, stamp)
            old = db.execute("SELECT route,incoming,anchor,target,nonce,payload FROM receipts WHERE oid=?",
                             (oid,)).fetchone()
            if old is not None:
                return bool(old == values)
            if db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0] >= LIMIT:
                return False
            db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?,?)", (oid, now, *values))
            _bind_attempt(db, now, owner, profile, oid)
            return True
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return False


def discard_rejected(home: Path, oid: str, nonce: str) -> None:
    """A permanently refused first card must not be retried as a card at boot."""
    if os.name == "posix":
        try:
            with _receipts(home) as db:
                removed = db.execute("DELETE FROM receipts WHERE oid=? AND nonce=? AND target=''", (oid, nonce))
                if removed.rowcount and db.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='bindings'").fetchone():
                    db.execute("DELETE FROM bindings WHERE oid=? AND message=''", (oid,))
        except (OSError, sqlite3.Error):
            pass


def lookup(home: Path, app: str, profile: str, chat: str, thread: str,
           content: str, payload: str | Callable[[int], str | None], *, compute: Callable[[str, str, str], str],
           started: Callable[[int], int | None] | None = None, matches: Callable[[int, int], bool] | None = None,
           project_facts: Callable[[int, Facts], str | None] | None = None,
           project_style: Callable[[int, Facts | None, dict], str | None] | None = None,
           claim: Claim | None = None) -> Write | None:
    """Only reconcile a unique, native re-claim already owned by this process.

    Hermes 1.0.4 supplies neither the obligation id nor the reply anchor to
    adapter.send on recovery. Its SQLite ledger is inspected read-only. Never
    scan for work. A marker or matching text alone proves nothing.
    """
    if os.name != "posix":
        return None
    try:
        if claim is None and started is not None and matches is not None:
            claim = read_claim(home, profile, chat, thread, content, started, matches)
        if not claim:
            return None
        oid, session, created = claim.oid, claim.session, claim.created
        with _receipts(home, readonly=True) as cache:
            row = cache.execute("SELECT created,route,incoming,anchor,target,nonce,payload FROM receipts "
                                "WHERE oid=?", (oid,)).fetchone()
        if not row:
            return None
        when, route, incoming, anchor, target, nonce, stamp = row
        now = time.time()
        if not isinstance(stamp, bytes):
            return None
        facts = style = entity = None
        if len(stamp) == 32:
            seconds, key = 0, stamp
        elif len(stamp) == 38 and stamp.startswith(b"t1"):
            seconds, key = int.from_bytes(stamp[2:6], "big"), stamp[6:]
            if not seconds:
                return None
        elif stamp.startswith((b"t3", b"t4")) and 40 < len(stamp) <= 4136 + MAX_FACT_BYTES and project_style:
            seconds, key = int.from_bytes(stamp[2:6], "big"), stamp[6:38]
            end = 40 + int.from_bytes(stamp[38:40], "big")
            if end > min(len(stamp), 4136):
                return None
            style = json.loads(stamp[40:end])
            if stamp.startswith(b"t4"):
                if (type(style) is not list or len(style) != 2 or not valid_entity(style[1])
                        or not target.startswith("om_")):
                    return None
                style, entity = style[0], tuple(style[1])
            if type(style) is not dict:
                return None
            if end < len(stamp):
                facts = Facts.load(stamp[end:])
                if facts is None:
                    return None
        elif stamp.startswith(b"t2") and 38 < len(stamp) <= 38 + MAX_FACT_BYTES and project_facts:
            seconds, key = int.from_bytes(stamp[2:6], "big"), stamp[6:38]
            facts = Facts.load(stamp[38:])
            if facts is None:
                return None
        else:
            return None
        # A retry may re-register the same native obligation, replacing its
        # created_at. The age of the FIRST Feishu write is never refreshed.
        if (not now - TTL < when <= now or not now - TTL < created <= now
                or route != _fingerprint(oid, app, profile, chat, thread, session,
                                         incoming, anchor, target, nonce, stamp.hex())
                or compute(session, incoming, content) != oid
                or not incoming.startswith("om_") or not anchor.startswith("om_")
                or (target and not target.startswith("om_")) or str(UUID(nonce)) != nonce):
            return None
        # The sender was checked on the original request. Do not restore a user
        # identity, an interactive handle or a live slot from a receipt.
        if style is not None and project_style:
            body = project_style(seconds, facts, style)
        elif facts is not None and project_facts:
            body = project_facts(seconds, facts)
        else:
            body = payload(seconds) if callable(payload) else payload
        if not body or key != digest(body):
            return None
        return Write(Owner(app, profile, chat, thread, "", session, incoming, anchor),
                     target, nonce, key, seconds, facts, style, entity)
    except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, ImportError, RecursionError, OverflowError):
        return None


def _confirmation(owner, profile, oid, message, when):
    return _fingerprint("confirmed", profile, owner.app, owner.profile, owner.chat, owner.thread,
                        owner.actor, owner.session, owner.incoming, owner.anchor, oid, message, str(when))


def _bind_attempt(db, now, owner, profile, oid):
    # Separate table: V6.1 still reads and writes its exact eight-column table
    # after a rollback. No raw account, actor, session or answer is persisted.
    db.execute("""CREATE TABLE IF NOT EXISTS bindings (
                oid TEXT PRIMARY KEY, created REAL NOT NULL, message TEXT NOT NULL, binding TEXT NOT NULL)""")
    db.execute("DELETE FROM bindings WHERE created<=?", (now - TTL,))
    if db.execute("SELECT COUNT(*) FROM bindings").fetchone()[0] < LIMIT:
        db.execute("INSERT OR IGNORE INTO bindings VALUES (?,?,?,?)", (
            oid, now, "", _confirmation(owner, profile, oid, "", now)))


def confirm(home, profile, owner, oid, message):
    """Only promote the first attempt. A retry cannot change the target or TTL."""
    if (os.name != "posix" or not oid or not owner.actor or not isinstance(message, str)
            or not message.startswith("om_")):
        return
    try:
        with _receipts(home) as db:
            row = db.execute("SELECT created FROM bindings WHERE oid=? AND message=''", (oid,)).fetchone()
            if row:
                when = row[0]
                db.execute("UPDATE bindings SET message=?, binding=? WHERE oid=? AND message='' AND binding=?",
                           (message, _confirmation(owner, profile, oid, message, when), oid,
                            _confirmation(owner, profile, oid, "", when)))
    except (OSError, sqlite3.Error, ValueError, TypeError):
        pass


def live_receipt(home, profile, owner, oid):
    """A fresh native obligation may reuse an ACK or an exact frozen write."""
    if os.name != "posix" or not oid or not owner.actor:
        return None
    try:
        with _receipts(home, readonly=True) as cache:
            row = cache.execute("SELECT created,message,binding FROM bindings WHERE oid=?", (oid,)).fetchone()
        if row:
            when, message, binding = row
            now = time.time()
            if (now - TTL < when <= now and isinstance(message, str)
                    and binding == _confirmation(owner, profile, oid, message, when)):
                if not message:
                    return Claim(oid, owner.session, when)
                if message.startswith("om_"):
                    return message
    except (OSError, sqlite3.Error, ValueError, TypeError):
        pass
    return None
