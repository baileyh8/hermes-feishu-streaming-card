"""One bounded display slot per inbound. No authority to run or approve tasks."""
from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
import hashlib
from time import monotonic
from typing import Awaitable, Callable, Literal
import uuid

from .facts import Facts


@dataclass(frozen=True, repr=False)
class Owner:
    app: str
    profile: str
    chat: str
    thread: str
    actor: str
    session: str
    incoming: str
    anchor: str = ""


@dataclass(frozen=True, repr=False)
class Receipt:
    state: Literal["confirmed", "rejected", "unknown", "conflict"]
    message_id: str = ""
    navigation: object | None = None


Writer = Callable[[Owner, str, str, str], Awaitable[Receipt]]


def valid_entity(value):
    return (isinstance(value, (list, tuple)) and len(value) == 3
            and isinstance(value[0], str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value[0])
            and type(value[1]) is int and 0 <= value[1] < 2**31 and type(value[2]) is bool)


def digest(payload: str) -> bytes:
    return hashlib.sha256(payload.encode()).digest()


@dataclass(repr=False)
class Slot:
    owner: Owner
    stream: str
    touched: float
    clock: Callable[[], float]
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    part: int = 0
    boundary: str = ""
    message_id: str = ""
    nonce: str = field(default_factory=lambda: str(uuid.uuid4()))
    last: bytes = b""
    pending: str = ""
    closing: bytes = b""
    closed: bool = False
    native: bool = False
    preview: str = ""
    timer: asyncio.TimerHandle | None = None
    sending: asyncio.Task[None] | None = None
    opened: float = field(init=False)
    sealed_seconds: int | None = None
    preface: bool = False
    approval_placeholder: bool = False
    frame_text: str = ""
    final_facts: Facts | None = None
    style: dict | None = None
    pages: dict[int, Receipt] = field(default_factory=dict)
    handed_off: bool = False
    retried: bool = False
    notified: bool = False
    motion: object | None = None

    def __post_init__(self) -> None:
        self.opened = self.touched

    def elapsed(self, *, final: bool) -> int:
        # Measure only this adapter's observed turn. A terminal retry always
        # describes the original render, even across a delayed native fallback.
        if self.sealed_seconds is not None:
            return self.sealed_seconds
        seconds = max(0, int(self.clock() - self.opened))
        if final:
            self.sealed_seconds = seconds
        return seconds

    def queue_preview(self, payload: str, write: Writer, interval: float = 0.4) -> bool:
        """At most one trailing snapshot and one write. Never ACK a final here."""
        if self.native or self.closing or self.handed_off:
            return False
        self.touched = self.clock()
        if self.pending and self.sending is None:
            return True  # keep ambiguous writes immutable until the final
        self.preview = payload
        if self.timer is None and self.sending is None:
            self.timer = asyncio.get_running_loop().call_later(interval, self._start, write, interval)
        return True

    def _start(self, write: Writer, interval: float) -> None:
        self.timer = None
        self.sending = asyncio.create_task(self._flush(write, interval))

    async def _flush(self, write: Writer, interval: float) -> None:
        try:
            if self.preview:
                body, self.preview = self.preview, ""
                await self.publish(body, False, write)
        finally:
            self.sending = None
            if self.preview:
                body, self.preview = self.preview, ""
                self.queue_preview(body, write, interval)

    def stop_preview(self) -> None:
        if self.timer is not None:
            self.timer.cancel()
            self.timer = None
        self.preview = ""
        self.frame_text = ""

    def advance(self, reason: str) -> bool:
        # Called synchronously on the adapter's event loop. An extra empty
        # seed on its own is not evidence that a second segment is due.
        if self.lock.locked() or not self.closed or self.boundary != reason or self.native:
            return False
        self.part += 1
        self.nonce = str(uuid.uuid4())
        self.boundary = self.message_id = ""
        self.last = self.closing = b""
        self.sealed_seconds = None
        self.final_facts = None
        self.pages.clear()
        self.motion = None
        self.retried = self.notified = self.handed_off = False
        self.preface = False
        self.approval_placeholder = False
        self.closed = False
        return True

    async def publish(self, payload: str, final: bool, write: Writer) -> Receipt:
        # Only this message is serialized, never the adapter, chat or session.
        if final:
            self.stop_preview()
        async with self.lock:
            self.touched = self.clock()
            key = digest(payload)
            if self.native:
                return Receipt("rejected")
            if self.handed_off:
                return Receipt("conflict")
            if self.closing and (not final or key != self.closing):
                return Receipt("conflict")
            if final:
                self.closing = key
            # A possibly successful create is immutable. Reconcile that exact
            # request before applying a later snapshot as an edit.
            if self.pending:
                receipt = await self._write(self.pending, write)
                if receipt.state != "confirmed":
                    return receipt
            if key != self.last:
                receipt = await self._write(payload, write)
                if receipt.state != "confirmed":
                    return receipt
            self.closed = final
            return Receipt("confirmed", self.message_id)

    async def _write(self, payload: str, write: Writer) -> Receipt:
        uncertain = bool(self.pending)
        self.pending = payload  # survives cancellation, including SDK work in another thread
        try:
            result = await write(self.owner, payload, self.message_id, self.nonce)
        except Exception:
            return Receipt("unknown")
        if result.state == "rejected" and not uncertain and not self.message_id:
            self.native = True
            self.pending = ""
            return result
        if (result.state != "confirmed" or not result.message_id
                or (self.message_id and result.message_id != self.message_id)):
            return Receipt("unknown")
        self.message_id = result.message_id
        self.last = digest(payload)
        self.pending = ""
        return result


class Book:
    """Single event-loop registry. A stream id only aliases its proven owner."""

    def __init__(self, limit: int = 256, ttl: float = 1800,
                 clock: Callable[[], float] = monotonic):
        self.limit = limit
        self.ttl = ttl
        self.clock = clock
        self.slots: dict[Owner, Slot] = {}

    def lookup(self, owner: Owner, stream: str = "") -> Slot | None:
        now = self.clock()
        for key, slot in tuple(self.slots.items()):
            if not slot.lock.locked() and slot.sending is None and now - slot.touched >= self.ttl:
                slot.stop_preview()
                del self.slots[key]
        item = self.slots.get(owner)
        if item and (not stream or item.stream == stream):
            return item
        return None

    def seed(self, owner: Owner, stream: str) -> Slot | None:
        slot = self.lookup(owner)
        if not stream:
            return None
        if slot:
            if slot.stream != stream or slot.native or slot.closing and not slot.advance("clarify"):
                return None
            return slot
        if len(self.slots) >= self.limit:
            return None
        if any(s.stream == stream or
               (s.owner.app, s.owner.incoming) == (owner.app, owner.incoming)
               for s in self.slots.values()):
            return None
        slot = Slot(owner, stream, self.clock(), self.clock)
        self.slots[owner] = slot
        return slot
