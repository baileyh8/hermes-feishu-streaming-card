"""Native final Cron cards, without a second transport or core modification.

A live scheduler-owned final answer can use one HFC card. The registered
standalone sender remains the stock sender EXCEPT when a prior card attempt
for this same bound fire/route must be reconciled, not posted again.
"""

from __future__ import annotations

import asyncio
import logging
import os
from functools import wraps
from inspect import signature
from threading import Lock
from weakref import WeakKeyDictionary

from . import cron_receipts, cron_queue_scope
from .appearance import render
from .settings import resolve
from .upstream.adapter import FeishuAdapter

# Absolute ceiling, with a per-send proof against the host's actual registered
# standalone/live chunking and the card renderer's own payload budget.
MAX_TEXT = 8000


def _single_native_chunk(content):
    try:
        from gateway.platform_registry import platform_registry
        from gateway.platforms.base import BasePlatformAdapter

        entry = platform_registry.get("feishu")
        limit = entry.max_message_length
        standalone = getattr(entry, "standalone_max_message_length", 0)
        if type(limit) is not int or limit <= 0:
            return False
        if type(standalone) is not int or standalone < 0:
            return False
        budget = min(MAX_TEXT, limit, standalone or limit)
        return len(content) <= budget and BasePlatformAdapter.truncate_message(
            content, budget
        ) == [content]
    except (ImportError, AttributeError, TypeError, ValueError):
        return False


# The scheduler's immutable execution object lives until its fire ends. This
# bridge protects a same-process fallback even if the receipt database becomes
# inaccessible after an attempted write; it never owns or extends the fire.
_ACTIVE = WeakKeyDictionary()
_ACTIVE_LOCK = Lock()
_CAPACITY_WARNED = False
_LOGGER = logging.getLogger(__name__)


def _warn_capacity():
    global _CAPACITY_WARNED
    with _ACTIVE_LOCK:
        if _CAPACITY_WARNED:
            return
        _CAPACITY_WARNED = True
    _LOGGER.warning("HFC6: Cron receipt capacity reached; new reports retain native Hermes delivery")


def _active(execution, chat, thread):
    with _ACTIVE_LOCK:
        return _ACTIVE.get(execution, {}).get((chat, thread or ""))


def _remember(execution, route, decision):
    with _ACTIVE_LOCK:
        routes = _ACTIVE.setdefault(execution, {})
        if decision is None:
            routes.pop((route.chat, route.thread), None)
        else:
            routes[(route.chat, route.thread)] = (route.fingerprint, decision)


def _claim(execution, route):
    """Atomically exclude a concurrent same-fire fallback before disk reservation."""
    with _ACTIVE_LOCK:
        routes = _ACTIVE.setdefault(execution, {})
        key = (route.chat, route.thread)
        prior = routes.get(key)
        if prior is not None:
            return _prior(prior, route)
        routes[key] = (route.fingerprint, cron_receipts.Decision("pending"))
        return None


def _prior(active, route):
    if active is None:
        return None
    fingerprint, decision = active
    return (
        decision
        if route is not None and fingerprint == route.fingerprint
        else cron_receipts.Decision("conflict")
    )


def _execution():
    try:
        from cron.execution_identity import current_cron_execution
        from hermes_cli.profiles import current_profile_name
        from hermes_constants import get_hermes_home, get_process_hermes_home

        execution = current_cron_execution()
        home = get_hermes_home()
        if (
            execution
            and home == get_process_hermes_home()
            and execution.profile == current_profile_name("default")
            and execution.profile
            and execution.execution_id
            and execution.job_id
        ):
            return home, execution
    except (ImportError, AttributeError, TypeError, ValueError, OSError):
        pass
    return None


def _route(execution, chat, thread, app, domain, content):
    try:
        if domain not in ("feishu", "lark"):
            return None
        return cron_receipts.Route(
            execution.execution_id,
            execution.profile,
            chat,
            thread or "",
            app,
            domain,
            content,
        )
    except (ValueError, TypeError, AttributeError):
        return None


def _known(result):
    from gateway.platforms.base import SendResult

    if result.state == "confirmed":
        return SendResult(success=True, message_id=result.message_id)
    return SendResult(
        success=False,
        error="HFC6: Cron card delivery not confirmed",
        raw_response={"delivery_uncertain": True},
    )


async def _topic_anchor(adapter, chat, thread):
    """No HFC write until the actual reply API target is proved in this exact topic."""
    try:
        anchor = await asyncio.wait_for(adapter._thread_anchor_for(thread), timeout=2)
        if not isinstance(anchor, str) or not anchor.startswith("om_"):
            return None
        request = adapter._build_get_message_request(anchor)
        response = await asyncio.wait_for(
            adapter._run_blocking(adapter._client.im.v1.message.get, request), timeout=2
        )
        if not adapter._response_succeeded(response):
            return None
        (item,) = response.data.items
        if (
            item.message_id == anchor
            and item.chat_id == chat
            and item.thread_id == thread
            and item.deleted is False
        ):
            return anchor
    except Exception:
        pass
    return None


async def send_final(adapter, chat, content, anchor, metadata):
    """Return None only BEFORE a card attempt (or after a proved rejection)."""
    scope = _execution()
    if (
        anchor
        or not isinstance(content, str)
        or not content.strip()
        or set(metadata) - {"job_id", "session_id", "thread_id", "notify"}
        or not metadata.get("session_id")
        or not isinstance(metadata["session_id"], str)
        or type(metadata.get("notify")) is not bool
    ):
        return None
    thread = metadata.get("thread_id") or ""
    if not isinstance(thread, str):
        return None
    proof = "fresh"
    if scope is None:
        queued = await asyncio.to_thread(
            cron_queue_scope.scope, metadata.get("job_id"), metadata["session_id"], chat, thread, content
        )
        if queued is None:
            return None
        home, execution, proof = queued
        if proof == "ambiguous":
            return _known(cron_receipts.Decision("conflict"))
    else:
        home, execution = scope
    if (
        metadata.get("job_id") != execution.job_id
        or adapter._delivery_profile() != execution.profile
        or not adapter._client
    ):
        return None
    route = _route(
        execution, chat, thread, adapter._app_id, adapter._domain_name, content
    )
    # Check a prior receipt before reading possibly changed configuration.
    memory = _prior(_active(execution, chat, thread), route)
    if memory:
        return _known(memory)
    if route is None:
        return None
    if os.name != "posix":
        return None
    saved = await asyncio.to_thread(cron_receipts.lookup, home, route)
    if saved.state in ("pending", "confirmed", "conflict"):
        bound = await asyncio.to_thread(cron_queue_scope.bind, home, execution, chat, thread)
        if bound is not None:
            _remember(bound, route, saved)
        return _known(saved)
    if proof != "fresh":
        # Cached queue identity can only reconcile an actual prior receipt.
        # It is never permission to begin a new native card.
        return None
    if saved.state != "absent":
        # The durable database is present but unreadable. Do not allow a
        # same-fire plain fallback just because eligibility or config changed.
        bound = await asyncio.to_thread(cron_queue_scope.bind, home, execution, chat, thread)
        if bound is not None:
            prior = _claim(bound, route)
        else:
            prior = None
        return _known(prior or cron_receipts.Decision("pending"))
    if (
        metadata["notify"] is not True
        or content != content.strip()
        or not _single_native_chunk(content)
    ):
        return None  # preserve quiet delivery and leave all split reports to Hermes
    try:
        settings = adapter._settings
        cron = settings.get("cron", {})
        if not isinstance(cron, dict) or cron.get("enabled", True) is not True:
            return None
        # Actual chat type, not a guessed default returned after a failed lookup.
        if not chat.startswith("oc_"):
            return None
        info = await asyncio.wait_for(adapter.get_chat_info(chat), timeout=2)
        kind = info.get("type")
        if info.get("raw_mode") not in ("p2p", "group") or kind not in ("dm", "group"):
            return None
        style, enabled = resolve(settings, execution.profile, route.app, chat, kind)
        if not enabled:
            return None
        style.setdefault(
            "layout",
            "mist"
            if adapter._mist
            else "single_line"
            if adapter._single_line
            else "task",
        )
        # No upstream session facts or elapsed-time information is invented.
        payload = render(content, seconds=0, style=style)
        if not payload or not payload.startswith("{"):
            return None
        if thread:
            anchor = await _topic_anchor(adapter, chat, thread)
            if not anchor:
                return None
    except Exception:
        return None
    bound = await asyncio.to_thread(cron_queue_scope.bind, home, execution, chat, thread)
    if bound is None:
        return None  # Never start a write without a retained exact queue identity.
    execution = bound
    prior = _claim(execution, route)
    if prior:
        return _known(prior)
    saved = await asyncio.to_thread(cron_receipts.reserve, home, route)
    if saved.state in ("pending", "confirmed", "conflict"):
        _remember(execution, route, saved)
        return _known(saved)
    if saved.state == "capacity":
        _remember(execution, route, None)
        _warn_capacity()
        return None  # the exact fresh route could not take a slot
    if saved.state != "fresh":
        return _known(cron_receipts.Decision("pending"))
    _remember(execution, route, cron_receipts.Decision("pending", saved.nonce))
    try:
        response = await adapter._send_raw_message(
            chat_id=chat,
            msg_type="interactive",
            payload=payload,
            reply_to=anchor,
            metadata={"thread_id": thread} if thread else {},
            uuid_value=saved.nonce,
        )
        if adapter._response_succeeded(response):
            mid = adapter._extract_response_field(response, "message_id")
            result_chat = adapter._extract_response_field(response, "chat_id")
            result_thread = adapter._extract_response_field(response, "thread_id")
            if result_chat not in (None, "", chat) or result_thread not in (
                None,
                "",
                thread,
            ):
                return _known(cron_receipts.Decision("pending", saved.nonce))
            if isinstance(mid, str) and mid.startswith("om_") and len(mid) <= 256:
                decision = cron_receipts.Decision("confirmed", saved.nonce, mid)
                await asyncio.to_thread(
                    cron_receipts.confirm, home, route, saved.nonce, mid
                )
                _remember(execution, route, decision)
                return _known(decision)
        # The official invalid-card rejection is the ONLY explicitly proved non-write.
        if getattr(response, "code", None) == 230099:
            if await asyncio.to_thread(
                cron_receipts.discard_proven_rejected, home, route, saved.nonce
            ):
                _remember(execution, route, None)
                return None
    except Exception:
        pass
    return _known(cron_receipts.Decision("pending", saved.nonce))


def standalone_sender(stock):
    @wraps(stock)
    async def send(
        pconfig,
        chat_id,
        message,
        *,
        thread_id=None,
        media_files=None,
        force_document=False,
        notify=None,
        job_id=None,
        session_id=None,
    ):
        scope = _execution()
        if scope is None and isinstance(message, str) and message.strip():
            queued = await asyncio.to_thread(
                cron_queue_scope.fallback_scope, job_id, session_id, chat_id, thread_id or "", message.strip()
            )
            if queued is not None:
                if queued[2] == "ambiguous":
                    return {"error": "HFC6: Cron card delivery not confirmed; not replayed",
                            "delivery": "uncertain"}
                scope = queued[:2]
        if scope is not None and isinstance(message, str) and message.strip():
            home, execution = scope
            active = _active(execution, chat_id, thread_id)
            saved = None
            try:
                # Same pinned settings resolver; no SDK client or raw secret exposure.
                config = FeishuAdapter._load_settings(
                    getattr(pconfig, "extra", {}) or {}
                )
                route = _route(
                    execution,
                    chat_id,
                    thread_id,
                    config.app_id,
                    config.domain_name,
                    message,
                )
                saved = _prior(active, route)
                if saved is None and route is not None:
                    saved = await asyncio.to_thread(cron_receipts.lookup, home, route)
            except (AttributeError, TypeError, ValueError, OSError):
                if active is not None:
                    saved = cron_receipts.Decision("conflict")
            if saved and saved.state == "confirmed" and not media_files:
                return {
                    "success": True,
                    "platform": "feishu",
                    "chat_id": chat_id,
                    "message_id": saved.message_id,
                }
            if saved and (
                saved.state in ("pending", "confirmed", "conflict")
                or (
                    saved.state == "unavailable"
                    and os.name == "posix"
                    and isinstance(chat_id, str)
                    and chat_id.startswith("oc_")
                    and len(message) <= MAX_TEXT
                )
            ):
                return {
                    "error": "HFC6: Cron card delivery not confirmed; not replayed",
                    "delivery": "uncertain",
                }
        return await stock(
            pconfig,
            chat_id,
            message,
            thread_id=thread_id,
            media_files=media_files,
            force_document=force_document,
        )

    # Hermes probes the signature for optional scheduler metadata. The
    # wrapped stock function has the older signature; advertise only what
    # this native wrapper itself accepts, without passing extras to stock.
    send.__signature__ = signature(send, follow_wrapped=False)
    return send
