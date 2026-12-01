"""Pinned Hermes v0.23.5 detection and producer admission replay (#559)."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import ModuleType, SimpleNamespace

import pytest

from hermes_feishu_card import admission_completion, admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership, plugin
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.plugin_config_bytes import (
    ConfigBytesRefused,
    FAMILIES,
    LAUNCH_SOURCES,
    verify_family,
    verify_launch_sources,
)
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)
from tests.integration.test_v0230_admission_sources import _build_modules
from tests.integration.test_v0234_source_binding import _isolated_hermes_modules


COMMIT_0235 = "a428f5344f777ccafe389c79d5b09384abef1437"
FILE_HASHES = {
    "gateway/session_authority.py": "f9e1a6f22101f87f33befe7429f974059074185aa5b8d4df7d02dc13b08a0934",
    "gateway/session_automation.py": "6dc4d8ec4dca00fbca32f9ee53f88e0fb52b9729e258a7d901f2c99e01f3ac0f",
    "gateway/run_background.py": "57bff0906f115c9694c48db16647b273b30c599968e6ee03bd82d09ffabc4a3d",
}


def pinned_v0235_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_0235_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_0235_PIN") == "1":
            pytest.fail("required v0.23.5 pinned source missing")
        pytest.skip("v0.23.5 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10)
    assert head.strip() == COMMIT_0235
    assert not subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], timeout=10)
    for relative_path, expected in FILE_HASHES.items():
        assert hashlib.sha256((root / relative_path).read_bytes()).hexdigest() == expected, relative_path
    return root


def test_v0235_detection_and_writer_bind_to_official_source(tmp_path):
    root = pinned_v0235_root()
    detection = detect_hermes(root)
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True
    verify_family(root, "pm-0235")
    assert verify_launch_sources(root) == "pm-0235"
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-0234")

    writer = tmp_path / "writer"
    names = set(FAMILIES["pm-0235"]) | set(LAUNCH_SOURCES["pm-0235"])
    for name in sorted(names):
        target = writer / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, target)
    for relative in ("hermes_cli/plugins_admission.py", "hermes_cli/main.py"):
        target = writer / relative
        initial = target.read_bytes()
        target.write_bytes(initial + b"\n# unowned change\n")
        try:
            with pytest.raises(ConfigBytesRefused):
                verify_launch_sources(writer)
        finally:
            target.write_bytes(initial)
    assert verify_launch_sources(writer) == "pm-0235"


def test_v0235_official_enable_refuses_modified_launch_dependencies(tmp_path, monkeypatch):
    source = pinned_v0235_root()
    dependencies = (
        "gateway/lifecycle_ledger.py",
        "gateway/memory_status.py",
        "hermes_cli/default_plugins_ensure.py",
        "hermes_cli/main_container.py",
        "hermes_cli/runtime_state.py",
        "hermes_cli/terminal_notify.py",
        "hermes_platform/resolver/__init__.py",
        "hermes_platform/resolver/base.py",
        "hermes_platform/resolver/core.py",
        "hermes_platform/resolver/git.py",
    )
    root = tmp_path / "checkout"
    files = set(FAMILIES["pm-0235"]) | set(LAUNCH_SOURCES["pm-0235"]) | set(dependencies)
    for name in sorted(files):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    assert verify_launch_sources(root) == "pm-0235"

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 54\nplugins: {}\n"
    config.write_bytes(before)
    python = Path(sys.executable)
    binding = plugin.HermesRuntimeBinding(
        checkout_root=root,
        runtime_python=python,
        runtime_python_resolved=python.resolve(),
        python_identity="sha256:" + "0" * 64,
        hermes_home=home,
        config_path=config,
        purelib=home,
        platlib=home,
    )

    def unexpected_launch(*_args, **_kwargs):
        pytest.fail("modified launch dependency reached the official CLI")

    monkeypatch.setattr(plugin.subprocess, "run", unexpected_launch)
    for relative in dependencies:
        target = root / relative
        original = target.read_bytes()
        target.write_bytes(b"# unowned replacement\n")
        try:
            with pytest.raises(plugin.PluginConfigRefused) as caught:
                plugin._run_official_enable(binding)
            assert str(caught.value) == (
                f"official plugin enable root is invalid (launch:launch-source-drift:{relative})"
            )
            assert config.read_bytes() == before
        finally:
            target.write_bytes(original)

    if os.name == "posix":
        relative = "hermes_platform/resolver/git.py"
        target = root / relative
        target.unlink()
        target.symlink_to(source / relative)
        with pytest.raises(plugin.PluginConfigRefused, match="launch-source-symlink"):
            plugin._run_official_enable(binding)
        assert config.read_bytes() == before


def test_v0235_installed_topology_validates_automation_bytes_and_bindings(tmp_path, monkeypatch):
    source = pinned_v0235_root()
    root = tmp_path / "source"
    names = {
        *DECOMPOSED_SOURCE_TARGETS,
        *DECOMPOSED_PEER_SOURCES,
        "hermes_cli/__init__.py",
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_0235),
    }
    for name in sorted(names):
        if (source / name).is_file():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
    original = {name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    rendered = decomposed_ownership.render(original, peer_sources=read_peer_contract_sources(root))
    assert {name: hashlib.sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_0235
    )
    for name, raw in rendered.items():
        (root / name).write_bytes(raw)
    assert detect_hermes(root).compatibility == "full"

    for relative in ("gateway/session_automation.py", "gateway/session_envelope.py"):
        path = root / relative
        initial = path.read_bytes()
        path.write_bytes(initial + b"\n# unowned change\n")
        try:
            detection = detect_hermes(root)
            assert detection.compatibility == "partial", relative
            assert detection.capabilities["admission_completion"] is False
        finally:
            path.write_bytes(initial)

    pair = topology.source_bytes_0235(root)
    assert pair is not None
    modules = _build_modules(
        root, pair[1], functions=topology.FUNCTIONS_0235,
        decorated=topology.DECORATED_0235, sync_decorated=topology.SYNC_DECORATED_0235,
    )
    persistence = modules["gateway.session_persistence"].authority_persistence
    for name in ("session_ingress", "session_authority", "session_settlement_recovery", "session_automation"):
        modules["gateway." + name].authority_persistence = persistence
    sqlite_prefix = "persistence.sqlite.authority."
    admissions, store, runtime, helpers, ends = (
        modules[sqlite_prefix + name]
        for name in ("admissions", "_admission_store", "runtime", "_runtime", "_runtime_ends")
    )
    admissions.store = store
    admissions.refused = runtime.refused = helpers.refused
    runtime._runtime_ends = ends
    store.retry_input = helpers.retry_input = modules["persistence.authority.vocabulary"].retry_input
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)

    verified = admission_completion._verified_with_mode()
    assert verified is not None and verified[2] is True
    automation = modules["gateway.session_automation"]
    monkeypatch.setattr(automation, "authority_persistence", lambda authority: authority.persistence)
    assert admission_completion._verified_with_mode() is None


@pytest.mark.asyncio
async def test_v0235_producer_replay_keeps_one_admission(tmp_path, monkeypatch):
    root = pinned_v0235_root()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("HERMES_STATE_DB_GUARD_BYPASS", "1")
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    with _isolated_hermes_modules(root, extra_prefixes=("tools",)):
        from gateway import session_local_recovery
        from gateway.config import Platform
        from gateway.platforms.event import MessageEvent, MessageType
        from gateway.session import SessionSource
        from gateway.session_authority import LiveSession, SessionAuthority
        from gateway.session_automation import AdmissionReplay
        from gateway.session_contract import SessionRef
        from persistence.conversation.sessions import NewSession
        from persistence.core.errors import AuthorityRefusal
        from persistence_assembly import open_persistence, profile_scope

        # A direct local owner has no lineage to traverse. Supply the import
        # used by that walk without bringing up the Gateway runner in this test.
        run = ModuleType("gateway.run")
        run._USER_BOUNDARY_END_REASONS = ()
        monkeypatch.setitem(sys.modules, "gateway.run", run)

        session_id = "qa-replay-session"
        route = "agent:main:local:dm:" + session_id
        source = SessionSource(platform=Platform.LOCAL, chat_id=session_id, chat_type="dm")
        entry = SimpleNamespace(session_id=session_id, session_key=route, suspended=False)
        adapter = SimpleNamespace(authorize_source=lambda candidate: candidate is source)
        runner = SimpleNamespace(
            _draining=False,
            _adapter_for_source=lambda candidate: adapter if candidate is source else None,
            session_store=SimpleNamespace(
                _generate_session_key=lambda _source: route,
                lookup_by_session_key=lambda key: entry if key == route else None,
            ),
        )
        store = open_persistence(profile_scope(home=tmp_path), eager=True)
        try:
            epoch = store.runtime.begin_epoch(instance_id="qa-replay")
            store.sessions.create(NewSession(session_id=session_id, source="local"))
            authority = SessionAuthority(
                runner, profile_id=str(tmp_path), instance_id="qa-replay", epoch=epoch, persistence=store,
            )
            authority.sessions[session_id] = LiveSession(source, route)
            ref = SessionRef(authority.profile_id, session_id)
            monkeypatch.setattr(session_local_recovery, "restore_local_session", lambda *_: ref)
            # Keep the real admission write and receipt. A fake viewer/drain
            # boundary lets this test inspect the committed FIFO before a turn.
            monkeypatch.setattr(authority, "_publish_pending", lambda _ref: None)
            monkeypatch.setattr(authority, "_schedule", lambda _ref: None)

            async def admit(text, replay):
                event = MessageEvent(
                    text=text, message_type=MessageType.TEXT, source=source, internal=True,
                    metadata={"gateway_session_key": route, "gateway_session_id": session_id},
                )
                return await authority.admit_automation(adapter, event, "qa-request", replay=replay)

            with pytest.raises(AuthorityRefusal, match="not_found"):
                await admit("producer note", AdmissionReplay(existing_only=True))
            assert store.admissions.list(session_id=session_id, pending_only=False) == []
            created = AdmissionReplay()
            receipt = await admit("producer note", created)
            assert created.created is True
            replay = AdmissionReplay(existing_only=True)
            repeated = await admit("producer note", replay)
            assert replay.created is False
            assert repeated.admission_id == receipt.admission_id
            with pytest.raises(AuthorityRefusal, match="admission_conflict"):
                await admit("different note", AdmissionReplay(existing_only=True))
            [only] = store.admissions.list(session_id=session_id, pending_only=False)
            assert (only.admission_id, only.status, only.payload["text"]) == (
                receipt.admission_id, "queued", "producer note",
            )
        finally:
            store.close()
