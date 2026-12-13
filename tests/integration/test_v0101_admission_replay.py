"""Real v1.0.1 admission binding and duplicate producer replay."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace

import pytest

from hermes_feishu_card import admission_completion, admission_topology_0226 as topology
from tests.integration.test_v0230_admission_sources import _build_modules
from tests.integration.test_v0234_source_binding import _isolated_hermes_modules


COMMIT_0101 = "1432f26bd6df5474ce36fb3c77acf4555de283c7"


def pinned_v0101_root() -> Path:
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


def test_v0101_verified_mode_binds_real_admission_functions(tmp_path, monkeypatch):
    root = pinned_v0101_root()
    pair = topology.source_bytes_0102(root)
    assert pair is not None
    modules = _build_modules(
        root, pair[1], functions=topology.FUNCTIONS_0102,
        decorated=topology.DECORATED_0102,
        sync_decorated=topology.SYNC_DECORATED_0102,
    )
    persistence = modules["gateway.session_persistence"].authority_persistence
    for name in (
        "session_ingress", "session_authority", "session_settlement_recovery",
        "session_automation",
    ):
        modules["gateway." + name].authority_persistence = persistence
    sqlite_prefix = "persistence.sqlite.authority."
    admissions, store, runtime, helpers, ends = (
        modules[sqlite_prefix + name]
        for name in ("admissions", "_admission_store", "runtime", "_runtime", "_runtime_ends")
    )
    admissions.store = store
    admissions.refused = runtime.refused = helpers.refused
    runtime._runtime_ends = ends
    store.retry_input = helpers.retry_input = (
        modules["persistence.authority.vocabulary"].retry_input
    )
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)

    verified = admission_completion._verified_with_mode()
    assert verified is not None and verified[2] is True
    automation = modules["gateway.session_automation"]
    monkeypatch.setattr(automation, "authority_persistence", lambda authority: authority.persistence)
    assert admission_completion._verified_with_mode() is None


@pytest.mark.asyncio
async def test_v0101_producer_replay_keeps_one_admission(tmp_path, monkeypatch):
    root = pinned_v0101_root()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("HERMES_STATE_DB_GUARD_BYPASS", "1")
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    with _isolated_hermes_modules(root, extra_prefixes=("tools", "terminal_backends")):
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
                runner, profile_id=str(tmp_path), instance_id="qa-replay",
                epoch=epoch, persistence=store,
            )
            authority.sessions[session_id] = LiveSession(source, route)
            ref = SessionRef(authority.profile_id, session_id)
            monkeypatch.setattr(session_local_recovery, "restore_local_session", lambda *_: ref)
            monkeypatch.setattr(authority, "_publish_pending", lambda _ref: None)
            monkeypatch.setattr(authority, "_schedule", lambda _ref: None)

            async def admit(text, replay):
                event = MessageEvent(
                    text=text, message_type=MessageType.TEXT, source=source, internal=True,
                    metadata={"gateway_session_key": route, "gateway_session_id": session_id},
                )
                return await authority.admit_automation(
                    adapter, event, "qa-request", replay=replay
                )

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
