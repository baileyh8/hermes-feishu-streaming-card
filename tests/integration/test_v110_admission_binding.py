"""v1.1.0 verified admission must bind real settlement and worker targets."""
from __future__ import annotations

import builtins
import sys
from types import FunctionType

from hermes_feishu_card import admission_completion
from hermes_feishu_card import admission_topology_0226 as topology
from tests.integration.test_v0230_admission_sources import _build_modules
from tests.integration.test_v110_source_binding import pinned_v110_root


def test_v110_verified_admission_binds_claim_and_mutation_targets(monkeypatch):
    root = pinned_v110_root()
    pair = topology.source_bytes_110(root)
    assert pair is not None
    modules = _build_modules(
        root,
        pair[1],
        functions=topology.FUNCTIONS_110,
        decorated=topology.DECORATED_110,
        sync_decorated=topology.SYNC_DECORATED_110,
    )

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
        for name in ("admissions", "_admission_store", "runtime", "_runtime", "_runtime_ends")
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
    assert admission_completion._verified() is not None

    def replacement(source, name, globals_):
        value = FunctionType(
            source.__code__, globals_, name, source.__defaults__
        )
        value.__kwdefaults__ = source.__kwdefaults__
        return value

    for module, name, fake in (
        (
            authority,
            "run_claimed_admission",
            replacement(
                authority.SessionAuthority._run_claimed,
                "run_claimed_admission",
                vars(authority),
            ),
        ),
        (
            settlement,
            "track_mutation",
            replacement(
                workers.track_mutation,
                "track_mutation",
                vars(settlement),
            ),
        ),
        (
            authority,
            "tracked_write",
            replacement(
                workers.tracked_write,
                "tracked_write",
                vars(authority),
            ),
        ),
    ):
        missing = object()
        original = vars(module).get(name, missing)
        setattr(module, name, fake)
        try:
            assert admission_completion._verified() is None, name
        finally:
            if original is missing:
                delattr(module, name)
            else:
                setattr(module, name, original)
        assert admission_completion._verified() is not None

    def rejects_builtin_fallback(module, name):
        missing = object()
        original = vars(module).get(name, missing)
        if original is not missing:
            delattr(module, name)
        try:
            setattr(builtins, name, object())
            assert admission_completion._verified() is None, (
                module.__name__, name
            )
        finally:
            if name in vars(builtins):
                delattr(builtins, name)
            if original is not missing:
                setattr(module, name, original)

    for binding in (
        (authority, "track_mutation"),
        (authority, "tracked_write"),
        (authority, "run_claimed_admission"),
        (settlement, "track_mutation"),
    ):
        rejects_builtin_fallback(*binding)
        assert admission_completion._verified() is not None
