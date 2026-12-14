"""v1.0.3 ledger seam: HFC prepares after the ledger records, before the send."""
from __future__ import annotations

import ast
import asyncio
import importlib
import logging
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

from hermes_feishu_card import hook_runtime
from hermes_feishu_card.install import patcher
from hermes_feishu_card.install.source_layout import read_peer_contract_sources


def _pinned_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_103_ROOT")
    if not configured:
        pytest.skip("v1.0.3 pinned source not supplied")
    root = Path(configured)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root


@pytest.fixture(autouse=True)
def _isolate_pinned_imports():
    """Load real Hermes from the pinned root without reusing pytest's namespaces."""
    saved_path = sys.path[:]
    names, saved_modules = set(), {}
    try:
        root = _pinned_root()
        pinned = str(root)
        names = {entry.name for entry in root.iterdir()}
        saved_modules = {
            name: module for name, module in sys.modules.items()
            if name.partition(".")[0] in names
        }
        for name in saved_modules:
            del sys.modules[name]
        sys.path[:] = [pinned, *(path for path in sys.path if path != pinned)]
        yield
    finally:
        sys.path[:] = saved_path
        for name in list(sys.modules):
            if name.partition(".")[0] in names:
                del sys.modules[name]
        sys.modules.update(saved_modules)


def _render():
    root = _pinned_root()
    patched = patcher.apply_base_patch(
        (root / "gateway/platforms/base.py").read_text(encoding="utf-8"),
        peer_sources=read_peer_contract_sources(root),
    )
    base = ast.parse(patched)
    ledger = ast.parse(
        (root / "gateway/platforms/base_delivery_ledger.py").read_text(encoding="utf-8")
    )
    cls, = [
        node for node in base.body
        if isinstance(node, ast.ClassDef) and node.name == "BasePlatformAdapter"
    ]
    methods = [
        node for node in cls.body
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name in {"_send_final_text", "send_final_ledgered"}
    ]
    funcs = [
        node for node in ledger.body
        if isinstance(node, ast.AsyncFunctionDef)
        and node.name in {"send_ledgered_final", "ledger_bracket"}
    ]
    assert len(methods) == len(funcs) == 2

    trace: list[object] = []
    captured: dict[str, object] = {}
    namespace = {
        "logger": logging.getLogger("v103-ledger-seam"),
        "_reply_anchor_for_event": lambda _event: "anchor",
        "stop_reply_clock": lambda *_args: None,
        "trace": trace,
    }
    for node in funcs + methods:
        exec("from __future__ import annotations\n" + ast.unparse(node), namespace)

    event = SimpleNamespace(source=SimpleNamespace(chat_id="isolated"))
    result = SimpleNamespace(success=True, message_id="confirmed")

    class Transport:
        name = "probe"
        calls = 0

        def _final_delivery_metadata(self, _source, metadata):
            return dict(metadata, routing="current")

        async def _send_with_retry(self, **kwargs):
            type(self).calls += 1
            trace.append(
                ("send", kwargs["content"], kwargs["reply_to"], kwargs["metadata"])
            )
            return result

    transport = Transport()

    class Adapter:
        send_final_ledgered = namespace["send_final_ledgered"]

        def _final_delivery_adapter(self, _source):
            return transport

        async def _record_delivery_obligation(
            self, event, session_key, content, adapter, ephemeral, routing_metadata=None
        ):
            captured["record"] = {
                "session_key": session_key,
                "content": content,
                "adapter": adapter,
                "ephemeral": ephemeral,
                "routing_metadata": dict(routing_metadata or {}),
            }
            trace.append(
                ("record", content, adapter, dict(routing_metadata or {}))
            )
            return "saved"

        async def _release_turn_marker(self, *_args):
            trace.append("release")

        async def _finalize_delivery_obligation(self, oid, value, source, adapter):
            captured["finalize"] = {
                "obligation_id": oid,
                "result": value,
                "source": source,
                "adapter": adapter,
            }
            trace.append(("finalize", oid, value, source, adapter))

    return namespace, event, result, transport, Adapter, trace, captured


def _identity_receipts(trace):
    return [
        item for item in trace
        if isinstance(item, tuple) and item[0] in {"record", "hook", "send", "finalize"}
    ]


@pytest.mark.parametrize("refused", [False, True])
def test_rendered_send_callback_keeps_ledger_identity(monkeypatch, refused):
    """Ledger row, hook, send and finalisation describe one exact payload."""
    namespace, event, result, transport, adapter_cls, trace, captured = _render()
    expected_metadata = {"test": True, "routing": "current"}
    proxy = hook_runtime._ExactCardDeliveryAdapterProxy(transport)

    async def prepare(values):
        trace.append(
            (
                "hook",
                values.get("delivery_adapter") is transport,
                values.get("obligation_id"),
                values.get("content"),
                values.get("reply_to"),
                dict(values.get("metadata") or {}),
            )
        )
        if refused:
            raise RuntimeError("synthetic hook refusal")
        # Production identity contract: same payload, transparent ACK adapter.
        return proxy, values["content"], values["reply_to"], values["metadata"]

    monkeypatch.setattr(
        hook_runtime, "prepare_decomposed_base_final_delivery", prepare
    )
    asyncio.run(
        namespace["_send_final_text"](
            adapter_cls(), event, "session", "body", {"test": True}, False, 0,
            lambda _result: trace.append("receipt"),
        )
    )

    receipts = _identity_receipts(trace)
    record, hook, *middle = receipts
    finalize = middle[-1]
    assert record == ("record", "body", transport, expected_metadata)
    assert hook == ("hook", True, "saved", "body", "anchor", expected_metadata)
    assert captured["record"]["adapter"] is transport
    assert captured["record"]["content"] == "body"
    assert captured["record"]["adapter"] is captured["finalize"]["adapter"]
    assert finalize[0] == "finalize"
    assert finalize[1] == "saved"
    assert finalize[3] is event
    assert finalize[4] is transport
    assert trace.count("release") == 1
    assert trace[-1] == "receipt"

    if refused:
        send, = [item for item in receipts if item[0] == "send"]
        assert send == ("send", "body", "anchor", expected_metadata)
        assert transport.calls == 1
        assert finalize[2] is result
    else:
        assert not [item for item in receipts if item[0] == "send"]
        assert transport.calls == 0
        assert finalize[2].success is True
        assert finalize[2] is not result
        assert proxy._delegate is transport


def _rendered_live_adapter(monkeypatch):
    """Compile rendered methods so the hook is found from real bodies."""
    namespace, *_rest = _render()
    root = _pinned_root()
    # Load the real peer ledger before swapping in the fake Base binding.
    importlib.import_module("gateway.platforms.base_delivery_ledger")
    patched = patcher.apply_base_patch(
        (root / "gateway/platforms/base.py").read_text(encoding="utf-8"),
        peer_sources=read_peer_contract_sources(root),
    )
    base = ast.parse(patched)
    cls, = [
        node for node in base.body
        if isinstance(node, ast.ClassDef) and node.name == "BasePlatformAdapter"
    ]
    wanted = {
        "_process_message_background",
        "_process_message_in_task",
        "_send_final_text",
        "send_final_ledgered",
    }
    for node in cls.body:
        if isinstance(node, ast.AsyncFunctionDef) and node.name in wanted:
            exec("from __future__ import annotations\n" + ast.unparse(node), namespace)
    live = type(
        "BasePlatformAdapter",
        (),
        {name: namespace[name] for name in sorted(wanted)},
    )
    base_module = ModuleType("gateway.platforms.base")
    base_module.BasePlatformAdapter = live
    monkeypatch.setitem(sys.modules, base_module.__name__, base_module)
    return live


def test_rendered_v103_hook_is_live_and_rejects_missing_targets(monkeypatch):
    live = _rendered_live_adapter(monkeypatch)
    assert hook_runtime._exact_base_delivery_hook_available()

    async def empty(*_args, **_kwargs):
        return None

    for attr in ("_process_message_in_task", "_send_final_text", "send_final_ledgered"):
        original = getattr(live, attr)
        setattr(live, attr, empty)
        try:
            assert not hook_runtime._exact_base_delivery_hook_available(), attr
        finally:
            setattr(live, attr, original)
    assert hook_runtime._exact_base_delivery_hook_available()


def test_real_prepare_keeps_ledger_payload_without_stage():
    """The real no-stage fallback hands the ledger's exact payload to the send."""
    namespace, event, _result, transport, adapter_cls, trace, captured = _render()
    asyncio.run(
        namespace["_send_final_text"](
            adapter_cls(), event, "session", "body", {"test": True}, False, 0,
            lambda _result: trace.append("receipt"),
        )
    )
    record = next(item for item in trace if isinstance(item, tuple) and item[0] == "record")
    send = next(item for item in trace if isinstance(item, tuple) and item[0] == "send")
    assert send == ("send", record[1], "anchor", record[3])
    assert record[1] == "body"
    assert captured["record"]["adapter"] is captured["finalize"]["adapter"] is transport
    assert captured["record"]["routing_metadata"] == record[3] == {
        "test": True, "routing": "current",
    }
