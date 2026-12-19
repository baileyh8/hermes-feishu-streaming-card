"""Contract and anchor regression tests for Hermes v1.0.6 / v1.0.7."""
from __future__ import annotations

import ast
import textwrap

import pytest

from hermes_feishu_card.install.gateway_contracts import find_stale_interrupted_location
from hermes_feishu_card.install.patcher import (
    NATIVE_REDELIVERY_PATCH_BEGIN,
    _apply_native_redelivery_patch,
    _find_redelivery_adapter_send,
)


def _sample_v106_startup() -> str:
    return textwrap.dedent(
        """\
        class GatewayRunner:
            async def _redeliver_claimed_obligations(self, claimed: list, *, relay_adapter=None) -> int:
                redelivered = 0
                for row in claimed:
                    adapter = await resolve_obligation_adapter(self, row, relay_adapter=relay_adapter)
                    if adapter is None:
                        continue
                    content = row["content"]
                    metadata = {"thread_id": row["thread_id"]} if row.get("thread_id") else None
                    try:
                        relay = getattr(adapter, "platform", None) is Platform.RELAY and row["platform"] != "relay"
                        send = (send_relay_obligation(self, adapter, row, content, metadata) if relay else
                                adapter.send(chat_id=row["chat_id"], content=content, metadata=metadata))
                        if (row.get("session_key") or "").startswith("cron:"):
                            send = recording_cron_delivery(send, partial(record_replayed_cron, row))
                        result = await send
                        if relay and result is None:
                            continue
                    except Exception:
                        result = None
                return redelivered
        """
    )


def test_find_redelivery_adapter_send_matches_v106_deferred_send():
    src = _sample_v106_startup()
    tree = ast.parse(src)
    cls = tree.body[0]
    func = cls.body[0]
    node = _find_redelivery_adapter_send(func)
    assert node is not None
    assert isinstance(node, ast.Assign)
    assert node.targets[0].id == "send"


def test_apply_native_redelivery_patch_inserts_before_send_and_is_idempotent():
    src = _sample_v106_startup()
    patched = _apply_native_redelivery_patch(src)
    assert NATIVE_REDELIVERY_PATCH_BEGIN in patched
    assert patched.index(NATIVE_REDELIVERY_PATCH_BEGIN) < patched.index("send = (send_relay_obligation")
    assert _apply_native_redelivery_patch(patched) == patched


def test_stale_interrupted_location_accepts_v107_local_settle_guard():
    src = textwrap.dedent(
        """\
        async def _handle_message(self, event, source, _quick_key, run_generation):
            agent_result = await self._run_agent(
                source=source,
                session_key=session_key,
                run_generation=run_generation,
                event_message_id=self._reply_anchor_for_event(event),
            )
            if not self._is_session_run_current(_quick_key, run_generation):
                if source.platform == Platform.LOCAL:
                    await settle_stale_local_reply(self, agent_result, prepared.persist_user_display_kind, event.reply_expected)
                self._hmwa_discard_stale_result(source, _quick_key, run_generation)
                return None
        """
    )
    tree = ast.parse(src)
    handler = tree.body[0]
    lines = src.splitlines(keepends=True)
    idx, indent = find_stale_interrupted_location(handler, lines)
    assert lines[idx].strip() == "if source.platform == Platform.LOCAL:"
    assert indent == "        "


def test_stale_interrupted_location_rejects_unknown_guard_mutation():
    src = textwrap.dedent(
        """\
        async def _handle_message(self, event, source, _quick_key, run_generation):
            agent_result = await self._run_agent(
                source=source,
                session_key=session_key,
                run_generation=run_generation,
                event_message_id=self._reply_anchor_for_event(event),
            )
            if not self._is_session_run_current(_quick_key, run_generation):
                unexpected_helper()
                self._hmwa_discard_stale_result(source, _quick_key, run_generation)
                return None
        """
    )
    tree = ast.parse(src)
    with pytest.raises(ValueError, match="stale result discard contract changed"):
        find_stale_interrupted_location(tree.body[0], src.splitlines(keepends=True))
