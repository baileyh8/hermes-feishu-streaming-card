"""Regression coverage for issue 600 admission claim ownership."""
from __future__ import annotations

import asyncio
import sys
from types import FunctionType, ModuleType

import pytest

from hermes_feishu_card import admission_completion as ac


class Box:
    pass


LEGACY_SOURCE = """
async def execute_admission(authority, ref, row):
    event = event_factory()
    return await probe(authority, ref, row, event)
"""

SPLIT_SOURCE = """
async def execute_admission(authority, ref, row):
    return await _execute_claimed(authority, ref, row)

async def _execute_claimed(authority, ref, row):
    event = event_factory()
    return await probe(authority, ref, row, event)
"""

MISMATCHED_SOURCE = """
async def execute_admission(authority, ref, row):
    return await _execute_claimed(inner_authority, inner_ref, inner_row)

async def _execute_claimed(authority, ref, row):
    event = event_factory()
    return await probe(authority, ref, row, event)
"""

NESTED_SOURCE = """
async def execute_admission(authority, ref, row):
    return await _execute_claimed(*inner_args(authority, ref, row))

async def _execute_claimed(authority, ref, row):
    event = event_factory()
    return await probe(authority, ref, row, event)
"""


def _ingress(source, event_factory, **globals_):
    module = ModuleType("gateway.session_ingress")
    module.__file__ = __file__
    module.event_factory = event_factory
    module.__dict__.update(globals_)
    exec(source, module.__dict__)
    return module


def _claim_references(event, authority, ref, row, ingress):
    async def probe(inner_authority, inner_ref, inner_row, inner_event):
        assert inner_authority is authority
        assert inner_ref is ref
        assert inner_row is row
        assert inner_event is event
        return ac._claim_frame(ingress)

    return probe


def test_claim_frame_reads_v108_split_event_and_preserves_legacy_frame():
    authority = Box()
    ref = Box()
    row = {"admission_id": "admission"}
    event = Box()

    ingress = _ingress(LEGACY_SOURCE, lambda: event)
    ingress.probe = _claim_references(
        event, authority, ref, row, ingress
    )
    legacy = asyncio.run(ingress.execute_admission(authority, ref, row))
    assert legacy["event"] is event
    assert legacy["authority"] is authority
    assert legacy["ref"] is ref
    assert legacy["row"] is row

    ingress = _ingress(SPLIT_SOURCE, lambda: event)
    ingress.probe = _claim_references(
        event, authority, ref, row, ingress
    )
    split = asyncio.run(ingress.execute_admission(authority, ref, row))
    assert split is not None
    assert split["event"] is event
    assert split["authority"] is authority
    assert split["ref"] is ref
    assert split["row"] is row


def test_claim_frame_rejects_isolated_inner_without_outer_pair():
    authority = Box()
    ref = Box()
    row = {"admission_id": "admission"}
    event = Box()

    ingress = _ingress(SPLIT_SOURCE, lambda: event)
    ingress.probe = _claim_references(
        event, authority, ref, row, ingress
    )
    assert asyncio.run(
        ingress._execute_claimed(authority, ref, row)
    ) is None


@pytest.mark.parametrize("field", ["authority", "ref", "row"])
def test_claim_frame_rejects_same_value_but_different_split_pair_identity(field):
    authority = Box()
    authority.owner = "authority"
    ref = Box()
    ref.session_id = "session"
    row = {"admission_id": "admission"}
    event = Box()

    inner_authority = Box() if field == "authority" else authority
    inner_ref = Box() if field == "ref" else ref
    inner_row = {"admission_id": "admission"} if field == "row" else row
    if field == "authority":
        inner_authority.owner = "authority"
    if field == "ref":
        inner_ref.session_id = "session"

    ingress = _ingress(
        MISMATCHED_SOURCE,
        lambda: event,
        inner_authority=inner_authority,
        inner_ref=inner_ref,
        inner_row=inner_row,
    )
    ingress.probe = _claim_references(
        event, inner_authority, inner_ref, inner_row, ingress
    )
    assert asyncio.run(
        ingress.execute_admission(authority, ref, row)
    ) is None
    assert (inner_authority is authority) is (field != "authority")
    assert inner_authority.owner == authority.owner
    assert (inner_ref is ref) is (field != "ref")
    assert inner_ref.session_id == ref.session_id
    assert (inner_row is row) is (field != "row")
    assert inner_row == row


def _nested_claim(monkeypatch, *, mismatched_nearest):
    authority_one, authority_two = Box(), Box()
    authority_one.owner = authority_two.owner = "authority"
    ref_one, ref_two = Box(), Box()
    ref_one.session_id = ref_two.session_id = "session"
    row_one = {"admission_id": "admission"}
    row_two = {"admission_id": "admission"}
    event_one, event_two = Box(), Box()

    events = iter((event_one, event_two))
    calls = 0
    nearest_authority = Box()
    nearest_authority.owner = authority_two.owner

    def inner_args(authority, ref, row):
        nonlocal calls
        calls += 1
        if mismatched_nearest and calls == 2:
            return nearest_authority, ref, row
        return authority, ref, row

    ingress = _ingress(
        NESTED_SOURCE,
        lambda: next(events),
        inner_args=inner_args,
    )

    async def probe(authority, ref, row, event):
        if event is event_one:
            return await ingress.execute_admission(
                authority_two, ref_two, row_two
            )
        return ac._claim_frame(ingress)

    ingress.probe = probe
    claim = asyncio.run(
        ingress.execute_admission(authority_one, ref_one, row_one)
    )
    return claim, (
        authority_two,
        ref_two,
        row_two,
        event_two,
    )


def test_claim_frame_uses_nearest_nested_pair(monkeypatch):
    claim, expected = _nested_claim(monkeypatch, mismatched_nearest=False)
    assert claim is not None
    assert claim["authority"] is expected[0]
    assert claim["ref"] is expected[1]
    assert claim["row"] is expected[2]
    assert claim["event"] is expected[3]


def test_claim_frame_does_not_fall_back_when_nearest_pair_is_mismatched(monkeypatch):
    claim, _ = _nested_claim(monkeypatch, mismatched_nearest=True)
    assert claim is None


def _guard_world(monkeypatch, ingress, source):
    adapter = Box()
    adapter._app_id = "app"
    db = Box()

    runner = Box()
    runner._adapter_for_source = lambda candidate: (
        adapter if candidate is source else None
    )
    runner._is_session_run_current = (
        lambda key, generation: key == "session" and generation == 42
    )

    live = Box()
    live.source = source
    live.route = "session"
    live.superseded = False
    live.task = None
    live.event_stream = Box()
    live.event_stream.execution = {}

    authority = Box()
    authority.runner = runner
    authority.epoch = 9
    authority.retiring = False
    authority.sessions = {"session": live}
    authority.db = db
    authority.instance_id = "instance"
    authority.profile_id = "default"
    authority.executing = {"session": 7}

    ref = Box()
    ref.session_id = "session"
    row = {
        "admission_id": "admission",
        "target_session_id": "session",
        "generation": 7,
        "owner_epoch": 9,
        "status": "started",
        "payload": {},
    }

    monkeypatch.setattr(
        ac,
        "_verified_with_mode",
        lambda: (ingress, ModuleType("gateway.session_authority"), False),
    )
    monkeypatch.setattr(ac, "mode", lambda _values: "handoff")
    monkeypatch.setattr(ac, "_authority_profile_matches", lambda *a, **k: True)
    monkeypatch.setattr(ac, "_authority_current", lambda *a, **k: True)
    monkeypatch.setattr(ac, "_base_extractor", lambda _adapter: object())
    monkeypatch.setattr(ac, "_get_admission_row", lambda *a, **k: row)
    monkeypatch.setattr(ac, "_row_route_matches", lambda *a, **k: True)
    monkeypatch.setattr(ac, "_install", lambda *a, **k: None)

    def guard_values(event):
        return {
            "event": event,
            "self": runner,
            "source": source,
            "session_key": "session",
            "run_generation": 42,
        }

    stage = {
        "payload": {
            "turn_id": "message",
            "chat_id": "chat",
            "thread_id": "",
            "data": {
                "profile_id": "default",
                "profile_source": "native",
                "admission_user_id": "user",
            },
        }
    }
    session_entry = Box()
    session_entry.session_id = "physical"

    def prepare_values(event):
        values = guard_values(event)
        values.update(
            session_entry=session_entry,
            response="answer",
        )
        return values

    return (
        authority,
        ref,
        row,
        guard_values,
        prepare_values,
        stage,
    )


def test_split_pair_guard_checks_inner_event_identity(monkeypatch):
    holder = {}
    source = Box()
    source.platform = "feishu"
    source.chat_id = "chat"
    source.thread_id = ""
    source.user_id = "user"
    source.profile_id = "default"

    def make_event():
        event = Box()
        event.source = source
        event.message_id = "message"
        event.internal = False
        event._claimed_owner = ("session", 7)
        return event

    frame_event = make_event()
    other_event = make_event()

    async def probe(authority, ref, row, event):
        ingress = holder["ingress"]
        (
            outer_authority,
            outer_ref,
            outer_row,
            guard_values,
            prepare_values,
            stage,
        ) = holder["world"]
        assert authority is outer_authority
        assert ref is outer_ref
        assert row is outer_row
        assert event is frame_event

        guard = ac.first_card_guard(guard_values(frame_event), "default")
        rejected_guard = ac.first_card_guard(
            guard_values(other_event), "default"
        )
        offer = ac.prepare(
            prepare_values(frame_event), stage, lambda *a, **k: None
        )
        rejected_offer = ac.prepare(
            prepare_values(other_event), stage, lambda *a, **k: None
        )
        return (
            callable(guard) and guard(),
            rejected_guard,
            offer,
            rejected_offer,
        )

    ingress = _ingress(SPLIT_SOURCE, lambda: frame_event)
    ingress.probe = probe
    holder["ingress"] = ingress
    world = _guard_world(monkeypatch, ingress, source)
    holder["world"] = world
    authority, ref, row, _, _, _ = world

    result = asyncio.run(
        ingress.execute_admission(authority, ref, row)
    )
    assert result[0] is True
    assert result[1] is None
    assert isinstance(result[2], ac.Completion)
    assert result[3] is None


def _v108_verified_runtime(monkeypatch):
    from hermes_feishu_card import admission_topology_0226 as topology
    from tests.integration.test_v0230_admission_sources import _build_modules
    from tests.integration.test_v108_source_binding import pinned_v108_root

    root = pinned_v108_root()
    pair = topology.source_bytes_108(root)
    assert pair is not None
    modules = _build_modules(
        root,
        pair[1],
        functions=topology.FUNCTIONS_108,
        decorated=topology.DECORATED_108,
        sync_decorated=topology.SYNC_DECORATED_108,
    )

    ingress = modules["gateway.session_ingress"]
    path = root / "gateway/session_ingress.py"
    compiled = compile(
        pair[1]["gateway.session_ingress"],
        str(path),
        "exec",
        dont_inherit=True,
    )
    defaults = topology._expected_function_defaults(
        pair[1]["gateway.session_ingress"],
        "_execute_claimed",
        vars(ingress),
        str(path),
    )
    assert defaults is not None
    inner = FunctionType(
        ac._compiled_code(compiled, "_execute_claimed"),
        vars(ingress),
        "_execute_claimed",
        defaults[0] or None,
    )
    inner.__kwdefaults__ = defaults[1] or None
    ingress._execute_claimed = inner

    persistence = modules["gateway.session_persistence"].authority_persistence
    for name in (
        "gateway.session_ingress",
        "gateway.session_authority",
        "gateway.session_settlement_recovery",
        "gateway.session_automation",
    ):
        modules[name].authority_persistence = persistence
    prefix = "persistence.sqlite.authority."
    admissions, store, runtime, helpers, ends = (
        modules[prefix + name]
        for name in (
            "admissions",
            "_admission_store",
            "runtime",
            "_runtime",
            "_runtime_ends",
        )
    )
    admissions.store = store
    admissions.refused = runtime.refused = helpers.refused
    runtime._runtime_ends = ends
    store.retry_input = helpers.retry_input = modules[
        "persistence.authority.vocabulary"
    ].retry_input
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)

    authority = modules["gateway.session_authority"]
    settlement = modules["gateway.session_settlement_recovery"]
    workers = modules["gateway.session_runtime_workers"]
    authority.track_mutation = workers.track_mutation
    authority.tracked_write = workers.tracked_write
    return ingress, path


@pytest.mark.parametrize("replacement_kind", ["shape", "globals"])
def test_v108_verified_rejects_and_restores_execute_claimed_drift(
    monkeypatch, replacement_kind
):
    ingress, path = _v108_verified_runtime(monkeypatch)
    assert ac._verified() is not None
    original = ingress._execute_claimed
    if replacement_kind == "shape":
        source = (
            "async def _execute_claimed(authority, ref, row):\n"
            "    return None\n"
        )
        compiled = compile(source, str(path), "exec", dont_inherit=True)
        replacement = FunctionType(
            ac._compiled_code(compiled, "_execute_claimed"),
            vars(ingress),
            "_execute_claimed",
        )
        replacement.__defaults__ = original.__defaults__
        replacement.__kwdefaults__ = original.__kwdefaults__
    else:
        replacement = FunctionType(
            original.__code__,
            {
                "__name__": ingress.__name__,
                "__builtins__": __builtins__,
            },
            original.__name__,
            original.__defaults__,
        )
        replacement.__kwdefaults__ = original.__kwdefaults__

    try:
        ingress._execute_claimed = replacement
        assert ac._verified() is None
    finally:
        ingress._execute_claimed = original
    assert ac._verified() is not None
