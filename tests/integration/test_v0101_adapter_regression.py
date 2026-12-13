"""Regression coverage for v1.0.1 rendered sources, hook probe and schema 57."""
from __future__ import annotations

import hashlib
from logging import getLogger
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import FunctionType, ModuleType, SimpleNamespace

import pytest

from hermes_feishu_card import admission_topology_0226 as topology, hook_runtime
from hermes_feishu_card.admission_completion import _compiled_code
from hermes_feishu_card.install import (
    decomposed_ownership,
    patcher,
    plugin_config_bytes as planner,
)
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)


COMMIT_0101 = "1432f26bd6df5474ce36fb3c77acf4555de283c7"


def _pinned_source() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_0101_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_0101_PIN") == "1":
            pytest.fail("required v1.0.1 pinned source missing")
        pytest.skip("v1.0.1 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_0101
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    return root


def test_rendered_v0101_adapter_stays_full_and_rejects_drift(tmp_path):
    source = _pinned_source()
    root = tmp_path / "source"
    names = {
        *DECOMPOSED_SOURCE_TARGETS,
        *DECOMPOSED_PEER_SOURCES,
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_0102),
    }
    for name in sorted(names):
        path = source / name
        if path.is_file():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    (root / "VERSION").write_text("v1.0.1\n", encoding="utf-8")

    original = {name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    rendered = decomposed_ownership.render(
        original, peer_sources=read_peer_contract_sources(root)
    )
    assert {name: hashlib.sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_0102
    )
    for name, raw in rendered.items():
        (root / name).write_bytes(raw)

    detection = detect_hermes(root)
    assert detection.version == "v1.0.1"
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True
    assert topology.source_bytes_0102(root) is not None

    target = root / "gateway/run_turn_persistence.py"
    baseline = target.read_bytes()
    target.write_bytes(baseline + b"\n# unowned change\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
        assert topology.source_bytes_0102(root) is None
    finally:
        target.write_bytes(baseline)
    assert detect_hermes(root).compatibility == "full"


@pytest.mark.asyncio
@pytest.mark.parametrize("hook_fails", [False, True])
async def test_v0101_live_split_base_hook_probe_and_ledger_order(monkeypatch, hook_fails):
    root = _pinned_source()
    base_path = root / "gateway/platforms/base.py"
    patched = patcher.apply_base_patch(
        base_path.read_text(encoding="utf-8"),
        peer_sources=read_peer_contract_sources(root),
    )
    compiled = compile(patched, str(base_path), "exec")
    peer = ModuleType("gateway.platforms.base_delivery_ledger")
    peer_path = root / "gateway/platforms/base_delivery_ledger.py"
    exec(compile(peer_path.read_bytes(), str(peer_path), "exec"), vars(peer))
    monkeypatch.setitem(sys.modules, peer.__name__, peer)

    base = ModuleType("gateway.platforms.base")
    vars(base)["__builtins__"] = __builtins__
    monkeypatch.setitem(sys.modules, base.__name__, base)
    trace = []
    base.ledger_bracket = peer.ledger_bracket
    base.logger = getLogger(__name__)
    base.stop_reply_clock = lambda *args: None

    class BasePlatformAdapter:
        name = "test"

        def _final_delivery_adapter(self, source):
            return self

        async def _record_delivery_obligation(self, event, session_key, content, adapter, ephemeral):
            trace.append(("record", content))
            return "obligation"

        async def _release_turn_marker(self, event):
            trace.append(("release",))

        async def _send_with_retry(self, **kwargs):
            trace.append(("send", kwargs["content"], kwargs["reply_to"], kwargs["metadata"]))
            return "result"

        async def _finalize_delivery_obligation(self, obligation_id, result, event, adapter):
            trace.append(("finalize", obligation_id, result))

    base.BasePlatformAdapter = BasePlatformAdapter
    for name in (
        "_process_message_background",
        "_process_message_in_task",
        "_send_final_text",
        "send_final_ledgered",
    ):
        code = _compiled_code(compiled, name, "BasePlatformAdapter")
        setattr(BasePlatformAdapter, name, FunctionType(code, vars(base), name))

    # Recognizes v1.0.1 split wrapper -> _process_message_in_task.
    assert hook_runtime._exact_base_delivery_hook_available() is True

    async def prepare(values):
        trace.append(("hook", values["content"], values["obligation_id"]))
        if hook_fails:
            raise ValueError("sidecar unavailable")
        return values["delivery_adapter"], "handoff", "new-reply", {"new": True}

    monkeypatch.setattr(hook_runtime, "prepare_decomposed_base_final_delivery", prepare)
    adapter = BasePlatformAdapter()
    event = SimpleNamespace(source=SimpleNamespace(chat_id="test-chat"))
    assert await adapter.send_final_ledgered(
        event, "session", "answer", {}, reply_to="reply", is_ephemeral_response=False,
    ) == ("result", adapter)
    send = ("answer", "reply", {}) if hook_fails else ("handoff", "new-reply", {"new": True})
    assert trace == [
        ("record", "answer"), ("release",), ("hook", "answer", "obligation"),
        ("send", *send), ("finalize", "obligation", "result"),
    ]

    # Drift in either ledger_bracket or wrapper fails closed.
    base.ledger_bracket = object()
    assert hook_runtime._exact_base_delivery_hook_available() is False
    base.ledger_bracket = peer.ledger_bracket
    BasePlatformAdapter._process_message_background = lambda self, event, session_key: None
    assert hook_runtime._exact_base_delivery_hook_available() is False


def test_official_migrated_config_schema_57_is_admitted(tmp_path, monkeypatch):
    root = tmp_path / "hermes"
    root.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    class _Config:
        version = 57

        def read_file_state(self, _path, **_kwargs):
            return None, f"_config_version: {self.version}\nplugins: {{}}\n".encode(), None

    config = _Config()
    monkeypatch.setattr(
        "hermes_feishu_card.install.posix_transaction.read_file_state",
        config.read_file_state,
    )
    monkeypatch.setattr(
        "hermes_feishu_card.install.config_backend_0226.verify_file_backend",
        lambda *_args, **_kwargs: object(),
    )
    monkeypatch.setattr(planner, "resolve_0226_home", lambda *_args: home)

    planner.verify_0226_admission(
        root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0101"]
    )
    for version in (54, 56, 58):
        config.version = version
        with pytest.raises(planner.ConfigBytesRefused) as caught:
            planner.verify_0226_admission(
                root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0101"]
            )
        assert caught.value.code == "upstream-migration-required"
