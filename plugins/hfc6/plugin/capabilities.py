"""Admission depends on the calls HFC makes, independent of the host version."""
from __future__ import annotations

import inspect


def accepts(fn, /, *args, **kwargs) -> bool:
    try:
        inspect.signature(fn).bind(*args, **kwargs)
    except (TypeError, ValueError):
        return False
    return True


def require(name, fn, /, *args, **kwargs):
    if not accepts(fn, *args, **kwargs):
        raise RuntimeError(f"HFC6: incompatible Hermes API {name}. Restore the official Feishu provider.")


def check_adapter(base):
    # Unbound methods include self. Never send a test message to detect a capability.
    require("send_final_ledgered", getattr(base, "send_final_ledgered", None),
            None, None, None, None, None, reply_to=None, is_ephemeral_response=False)
    require("_record_delivery_obligation", getattr(base, "_record_delivery_obligation", None),
            None, None, None, None, None, False, routing_metadata=None)
    require("_send_retry_is_final", getattr(base, "_send_retry_is_final", None), None, None)
    require("pause_typing_for_chat", getattr(base, "pause_typing_for_chat", None), None, None)


def check_host(ctx, fields, base):
    from approval.gate import list_gateway_approval_authority
    from approval.slash_confirm import resolve
    from gateway.delivery_ledger import compute_obligation_id
    from gateway.platforms.base import SendResult
    from gateway.session_context import bound_session_env
    from gateway.status import get_process_start_time, start_time_fingerprints_match

    check_adapter(base)
    require("register_platform", getattr(ctx, "register_platform", None), **fields)
    require("register_tool", getattr(ctx, "register_tool", None), name="", toolset="", schema={},
            handler=None, check_fn=None, requires_env=[], is_async=False, description="",
            emoji="", default_platforms=[])
    require("bound_session_env", bound_session_env, "")
    require("list_gateway_approval_authority", list_gateway_approval_authority, "")
    require("slash_confirm.resolve", resolve, session_key="", confirm_id="", choice="")
    require("compute_obligation_id", compute_obligation_id, "", "", "")
    require("get_process_start_time", get_process_start_time, 0)
    require("start_time_fingerprints_match", start_time_fingerprints_match, 0, 0)
    require("SendResult", SendResult, success=True, message_id="")
    require("SendResult", SendResult, success=False, error="", raw_response={})


def verified_audience(prompt, adapter, render, lookup) -> str | None:
    """Project only a complete body reproduced by the host for this exact request."""
    if getattr(prompt, "kind", "command") not in ("command", "file_write"):
        return None
    try:
        audience = lookup(prompt.session_key, prompt.request_id) if lookup else ""
        if not isinstance(audience, str) or getattr(prompt, "audience", "") not in ("", audience):
            return None
        extra = {"audience": audience} if audience else {}
        original, truncated = render(adapter, prompt.command, prompt.description, prompt.smart_denied,
                                     True, **extra)
        if truncated is False and prompt.text == original:
            return audience
    except Exception:
        # A missing formatter, stale request or new shape keeps the whole stock card.
        return None
    return None
