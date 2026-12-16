"""Pinned Hermes v1.0.0 authority admission and duplicate producer replay."""
from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace

import pytest

from tests.integration.test_v0234_source_binding import _isolated_hermes_modules
from tests.integration.test_v100_source_binding import pinned_v100_root


@pytest.mark.asyncio
async def test_v100_producer_replay_keeps_one_admission(tmp_path, monkeypatch):
    root = pinned_v100_root()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("HERMES_STATE_DB_GUARD_BYPASS", "1")
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    with _isolated_hermes_modules(root, extra_prefixes=("tools",)):
        device_bridge = ModuleType("gateway.user_device_bridge")
        device_bridge.note_connection = lambda *_args, **_kwargs: None
        monkeypatch.setitem(sys.modules, "gateway.user_device_bridge", device_bridge)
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
            callbacks: list[tuple[str, SessionRef]] = []
            monkeypatch.setattr(session_local_recovery, "restore_local_session", lambda *_: ref)
            monkeypatch.setattr(
                authority,
                "_publish_pending",
                lambda callback_ref: callbacks.append(("publish", callback_ref)),
            )
            monkeypatch.setattr(
                authority,
                "_schedule",
                lambda callback_ref: callbacks.append(("schedule", callback_ref)),
            )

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
            assert callbacks == []

            created = AdmissionReplay()
            receipt = await admit("producer note", created)
            assert created.created is True
            assert receipt.admission_id
            assert receipt.ref == ref
            assert callbacks == [("publish", ref), ("schedule", ref)]
            [created_row] = store.admissions.list(session_id=session_id, pending_only=False)
            assert created_row.admission_id == receipt.admission_id
            assert created_row.request_id == "qa-request"
            assert created_row.principal_id == "automation:" + route
            assert created_row.target_session_id == session_id
            assert created_row.status == "queued"
            assert created_row.payload["text"] == "producer note"
            descriptor = created_row.payload["local_automation_v1"]
            assert (descriptor["identity"], descriptor["owner"], descriptor["route"], descriptor["target"]) == (
                "qa-request", session_id, route, session_id,
            )
            original_payload = created_row.payload

            replay = AdmissionReplay(existing_only=True)
            repeated = await admit("producer note", replay)
            assert replay.created is False
            assert repeated == receipt
            assert repeated.admission_id == receipt.admission_id
            assert callbacks == [
                ("publish", ref), ("schedule", ref),
                ("publish", ref), ("schedule", ref),
            ]
            [only] = store.admissions.list(session_id=session_id, pending_only=False)
            assert only.admission_id == receipt.admission_id
            assert only.request_id == "qa-request"
            assert only.principal_id == "automation:" + route
            assert only.target_session_id == session_id
            assert only.status == "queued"
            assert only.payload == original_payload
            assert only.payload["text"] == "producer note"

            before_conflict = list(callbacks)
            with pytest.raises(AuthorityRefusal, match="admission_conflict"):
                await admit("different note", AdmissionReplay(existing_only=True))
            assert callbacks == before_conflict
            [only] = store.admissions.list(session_id=session_id, pending_only=False)
            assert only.admission_id == receipt.admission_id
            assert only.status == "queued"
            assert only.payload == original_payload
        finally:
            store.close()
