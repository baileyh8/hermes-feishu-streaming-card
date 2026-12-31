"""Host-facing delivery and interaction contracts. No version or source checks."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from weakref import ref

from .delivery import Owner, digest


@dataclass(repr=False)
class FinalDelivery:
    """One live Hermes ledger bracket, shared only through this adapter's context.

    A copied context alone cannot authorize a child. It must receive the exact
    routed metadata used by the host when recording this event's obligation.
    The mutable close crosses Task boundaries even after ContextVar.reset().
    """
    owner: Owner
    aliases: tuple
    body: bytes
    event: object
    task: object
    routing: object = None
    oid: str = ""
    active: bool = True

    @classmethod
    def open(cls, owner, aliases, text, event):
        return cls(owner, aliases, digest(text), event, ref(asyncio.current_task()))

    def bind(self, event, session, text, metadata, oid, compute):
        if (not self.active or self.event is not event or self.owner.session != session
                or self.body != digest(text) or not isinstance(oid, str) or not oid):
            return
        try:
            if compute(session, self.owner.incoming, text) != oid:
                return
        except Exception:
            return
        self.oid = oid
        if isinstance(metadata, dict):
            self.routing = metadata

    def matches(self, chat, content, metadata):
        if not self.active or chat != self.owner.chat or digest(content) != self.body:
            return False
        if self.task() is asyncio.current_task():
            return True
        return bool(self.oid and self.routing is not None and self.routing is metadata)

    def expired_send(self, chat, content, metadata):
        return (not self.active and self.routing is not None and self.routing is metadata
                and chat == self.owner.chat and digest(content) == self.body)

    def close(self):
        self.active = False
        self.event = None
        self.oid = ""


def can_stream(runner, source):
    """Optional host policy. Never enable streaming if it cannot be verified."""
    from gateway.display_config import resolve_display_setting
    from gateway.run import _load_gateway_config
    from gateway.run_config_loaders import streaming_config_for_source
    from gateway.session_authorities import active_authority
    from gateway.session_policy import policy_for_source
    from hermes_cli.plugins_dispatch import stream_held

    streaming = streaming_config_for_source(runner, source)
    if not streaming.globally_enabled or stream_held() or runner._show_reasoning_for_source(source):
        return False
    policy = policy_for_source(runner, source)
    config = policy.config(active_authority(runner), secrets=False) if policy else _load_gateway_config()
    override = resolve_display_setting(config, policy.platform if policy else "feishu", "streaming")
    return streaming.enabled_for(override) is True


def bound(name):
    from gateway.session_context import bound_session_env
    value = bound_session_env(name)
    return value if isinstance(value, str) else ""


def approval_ids(session):
    """An unavailable or unrecognizable list is never an empty queue."""
    try:
        from approval.gate import list_gateway_approval_authority
        rows = list_gateway_approval_authority(session)
        if isinstance(rows, (list, tuple)) and all(
                isinstance(row, dict) and isinstance(row.get("request_id"), str)
                and row["request_id"] for row in rows):
            return frozenset(row["request_id"] for row in rows)
    except Exception:
        pass
    return None


def awaiting_input(session):
    try:
        from approval.clarify_gateway import has_pending
        pending = has_pending(session)
        if type(pending) is bool:
            return pending
    except Exception:
        pass
    return None


def clarify_api():
    # The tools path is a forwarding shim on current hosts. Choose the module
    # as a unit; never try a second resolver after an uncertain submission.
    try:
        from approval import clarify_gateway as api
    except ImportError:
        from tools import clarify_gateway as api
    from .capabilities import accepts
    if (accepts(getattr(api, "get_pending", None), "")
            and accepts(getattr(api, "resolve_gateway_clarify", None), "", "")):
        return api
    return None


def replay_api():
    """A missing optional replay facility must not disable live delivery."""
    try:
        from gateway import delivery_ledger as ledger
        from gateway.status import get_process_start_time, start_time_fingerprints_match
        from .capabilities import accepts
        prefixes = tuple(value for key in ("RECOVERED_MARKER", "RECONNECTED_MARKER")
                         if isinstance((value := getattr(ledger, key, None)), str) and value)
        if prefixes and accepts(get_process_start_time, 0) and accepts(start_time_fingerprints_match, 0, 0):
            return prefixes, get_process_start_time, start_time_fingerprints_match
    except (ImportError, TypeError, AttributeError):
        pass
    return None


def live_form(entry):
    """Only project a supported, unexpired host wait window."""
    import math
    import time
    window = getattr(entry, "wait_window", None)
    if window is None:
        return True
    if not isinstance(window, (tuple, list)) or len(window) != 2:
        return False
    end = window[1]
    return end is None or (type(end) in (int, float) and math.isfinite(end) and time.time() < end)


def approval_matches(prompt, chat, session, request, budget):
    return (bool(request) and getattr(prompt, "request_id", None) == request
            and getattr(prompt, "chat_id", None) == chat and bool(session)
            and getattr(prompt, "session_key", None) == session
            and isinstance(getattr(prompt, "command", None), str)
            and len(prompt.command) <= budget)


def optional_review(prompt, adapter):
    """Keep official approval content when a host formatter moves or changes."""
    try:
        from gateway import approval_actor
        from gateway.platforms import base
        from .capabilities import verified_audience
        return verified_audience(prompt, adapter, getattr(base, "render_exec_approval", None),
                                 getattr(approval_actor, "request_audience_line", None))
    except (ImportError, AttributeError, TypeError):
        return None
