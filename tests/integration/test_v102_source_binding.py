"""Supplementary v1.0.2 backend-proof binding for the paired private writer."""
from pathlib import Path

import pytest

from hermes_feishu_card.install import plugin, plugin_config_bytes as writer
from hermes_feishu_card.install import pm_dependency
from hermes_feishu_card.install.detect import _select_hook_strategy

COMMIT_1002 = "750c82d8c6ea29fe0d431cd71d4baef86692eb64"
ENV_1002 = "HFC_UPSTREAM_102_ROOT"
REQUIRE_1002 = "HFC_REQUIRE_1002_PIN"
FAMILY = "pm-102"


def _pinned_v102_root() -> Path:
    import os
    import subprocess

    configured = os.environ.get(ENV_1002)
    if not configured:
        if os.environ.get(REQUIRE_1002) == "1":
            pytest.fail("required v1.0.2 pinned source missing")
        pytest.skip("v1.0.2 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == COMMIT_1002
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    return root


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("v2025.12.1", "legacy_gateway_run"),
        ("v2026.4.9", "legacy_gateway_run"),
        ("v2026.5.0", "gateway_run_013_plus"),
        ("v0.13.0", "gateway_run_013_plus"),
        ("v1.0.2", "gateway_run_013_plus"),
    ],
)
def test_hook_strategy_keeps_calendar_and_semver_boundaries(version, expected):
    assert _select_hook_strategy(version) == expected


def test_config_plan_requires_and_revalidates_backend_proof(monkeypatch, tmp_path):
    monkeypatch.setattr(writer, "verify_family", lambda *_: None)
    plan = writer.ConfigBytesPlan(b"plugins: {}\n", Path(tmp_path), FAMILY)
    with pytest.raises(writer.ConfigBytesRefused) as caught:
        plan.verify_source()
    assert (caught.value.code, caught.value.stage) == ("backend-unverified", "backend")

    calls = []

    class Proof:
        def verify(self):
            calls.append(True)

    writer.ConfigBytesPlan(
        b"plugins: {}\n", Path(tmp_path), FAMILY, backend_proof=Proof()
    ).verify_source()
    assert calls == [True]


def test_pm_admission_refuses_new_family_without_runtime_proof(monkeypatch, tmp_path):
    calls = []

    def refuse(*args, **kwargs):
        calls.append((args, kwargs))
        raise writer.ConfigBytesRefused(
            "runtime required for backend proof",
            code="backend-scope-missing",
            stage="backend",
        )

    monkeypatch.setattr(
        "hermes_feishu_card.install.plugin_config_bytes.verify_launch_sources",
        lambda root, family=None: FAMILY,
    )
    monkeypatch.setattr(
        "hermes_feishu_card.install.plugin_config_bytes.verify_0226_admission",
        refuse,
    )
    with pytest.raises(ValueError, match="PM admission refused"):
        pm_dependency._verify_observer_writer_before_admission(
            Path(tmp_path), family=FAMILY
        )
    assert calls and calls[0][1]["sources"] == writer.FAMILIES[FAMILY]


@pytest.mark.parametrize(
    "relative",
    (
        "agent/ssl_verify.py",
        "hermes_cli/stdio.py",
        "hermes_cli/venv_sync.py",
    ),
)
def test_official_enable_rejects_main_pre_dispatch_launch_drift(
    tmp_path, monkeypatch, relative
):
    import shutil

    source = _pinned_v102_root()
    root = tmp_path / "checkout"
    for name in sorted(
        set(writer.FAMILIES[FAMILY]) | set(writer.LAUNCH_SOURCES[FAMILY]) | {relative}
    ):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    assert writer.verify_launch_sources(root) == FAMILY

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 56\nplugins: {}\n"
    config.write_bytes(before)
    python = Path(__import__("sys").executable)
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
        pytest.fail("drifted pre-dispatch launch source reached the official CLI")

    monkeypatch.setattr(plugin.subprocess, "run", unexpected_launch)
    target = root / relative
    target.write_bytes(target.read_bytes() + b"\n# unowned launch drift\n")
    with pytest.raises(plugin.PluginConfigRefused) as caught:
        plugin._run_official_enable(binding)
    assert "launch-source-drift:" + relative in str(caught.value)
    assert config.read_bytes() == before


def test_rendered_adapter_and_drift(tmp_path):
    import hashlib
    import os
    import shutil
    import subprocess

    from hermes_feishu_card import admission_topology_0226 as topology
    from hermes_feishu_card.install import decomposed_ownership
    from hermes_feishu_card.install.detect import detect_hermes
    from hermes_feishu_card.install.source_layout import (
        DECOMPOSED_PEER_SOURCES,
        DECOMPOSED_SOURCE_TARGETS,
        read_peer_contract_sources,
    )

    configured = os.environ.get("HFC_UPSTREAM_102_ROOT")
    if not configured:
        pytest.skip("v1.0.2 pinned source not supplied")
    source = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == "750c82d8c6ea29fe0d431cd71d4baef86692eb64"

    root = tmp_path / "source"
    names = {
        *DECOMPOSED_SOURCE_TARGETS,
        *DECOMPOSED_PEER_SOURCES,
        "hermes_cli/__init__.py",
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_102),
    }
    for name in sorted(names):
        if (source / name).is_file():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)

    original = {name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    rendered = decomposed_ownership.render(
        original, peer_sources=read_peer_contract_sources(root)
    )
    assert {name: hashlib.sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_102
    )
    for name, raw in rendered.items():
        (root / name).write_bytes(raw)
    detection = detect_hermes(root)
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True

    drifted = root / "gateway/run_turn.py"
    initial = drifted.read_bytes()
    drifted.write_bytes(initial + b"\n# unowned change\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
    finally:
        drifted.write_bytes(initial)
    assert detect_hermes(root).compatibility == "full"

    # The approval-transport peer is not a managed patch target, but its exact
    # bytes still gate full admission. A same-AST change (comment/whitespace)
    # must fail source binding even though rendering would accept the AST.
    transport = root / "gateway/run_turn_runner_approval_transport.py"
    transport_bytes = transport.read_bytes()
    transport.write_bytes(transport_bytes + b"\n# unowned transport drift\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
    finally:
        transport.write_bytes(transport_bytes)
    assert detect_hermes(root).compatibility == "full"

    transport.unlink()
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
    finally:
        transport.write_bytes(transport_bytes)
    assert detect_hermes(root).compatibility == "full"


def test_rendered_adapter_exposes_exact_delivery_hook(monkeypatch):
    """The v1.0.2 extraction must still expose the owned Base delivery hook.

    Hermes v1.0.2 leaves ``_process_message_background`` as a scope wrapper and
    moves the delivery pipeline to ``_process_message_in_task``.  The rendered
    adapter is only usable when the live availability probe follows that
    extraction; otherwise an installed runtime silently disables HFC delivery.
    """
    import os
    import subprocess
    import sys
    from types import FunctionType, ModuleType

    from hermes_feishu_card import hook_runtime
    from hermes_feishu_card.admission_completion import _compiled_code
    from hermes_feishu_card.install.patcher import apply_base_patch
    from hermes_feishu_card.install.source_layout import read_peer_contract_sources

    configured = os.environ.get("HFC_UPSTREAM_102_ROOT")
    if not configured:
        pytest.skip("v1.0.2 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == "750c82d8c6ea29fe0d431cd71d4baef86692eb64"

    base_path = root / "gateway/platforms/base.py"
    compiled = compile(
        apply_base_patch(
            base_path.read_text(), peer_sources=read_peer_contract_sources(root)
        ),
        str(base_path),
        "exec",
    )
    peer = ModuleType("gateway.platforms.base_delivery_ledger")
    peer_path = root / "gateway/platforms/base_delivery_ledger.py"
    exec(compile(peer_path.read_bytes(), str(peer_path), "exec"), vars(peer))
    monkeypatch.setitem(sys.modules, peer.__name__, peer)

    base = ModuleType("gateway.platforms.base")
    monkeypatch.setitem(sys.modules, base.__name__, base)
    base.ledger_bracket = peer.ledger_bracket
    base.logger = peer.logger
    base.stop_reply_clock = lambda *args: None

    class BasePlatformAdapter:
        name = "test"

        def _final_delivery_adapter(self, source):
            return self

    base.BasePlatformAdapter = BasePlatformAdapter
    for name in (
        "_process_message_background",
        "_process_message_in_task",
        "_send_final_text",
        "send_final_ledgered",
    ):
        code = _compiled_code(compiled, name, "BasePlatformAdapter")
        setattr(
            BasePlatformAdapter,
            name,
            FunctionType(code, vars(base), name),
        )

    assert hook_runtime._exact_base_delivery_hook_available()


def _module_body(raw: str):
    import ast

    tree = ast.parse(raw)
    body = tree.body[1:] if ast.get_docstring(tree) is not None else tree.body
    return [ast.dump(node) for node in body]


def test_approval_transport_gate_binds_pinned_v1002_runner():
    """The v1.0.2 receipt must exercise the exact-AST approval-transport gate.

    Without ``_VERIFIED_APPROVAL_TRANSPORT_102`` the gateway callback contract
    raises before any patch is written, so a successful installation on the
    pinned tag depends on this peer being accepted.  The reverse controls prove
    the gate still rejects a missing peer and a semantic transport rewrite.
    """
    import hashlib
    import os
    import subprocess

    from hermes_feishu_card.install.patcher import (
        _VERIFIED_APPROVAL_TRANSPORT_102,
        _approval_callback_name,
    )
    from hermes_feishu_card.install.source_layout import read_peer_contract_sources

    configured = os.environ.get("HFC_UPSTREAM_102_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_1002_PIN") == "1":
            pytest.fail("required v1.0.2 pinned source missing")
        pytest.skip("v1.0.2 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == "750c82d8c6ea29fe0d431cd71d4baef86692eb64"

    target = "gateway/run_turn_runner_approval_transport.py"
    transport_bytes = (root / target).read_bytes()
    assert (
        hashlib.sha256(transport_bytes).hexdigest()
        == "6c0e8ee54c7892ff59802b62b9a51919a7798c1d1582fe07c706ff36e09a8355"
    )
    transport = transport_bytes.decode()
    assert _module_body(transport) == _module_body(_VERIFIED_APPROVAL_TRANSPORT_102)

    runner = (root / "gateway/run_turn_runner.py").read_text()
    peers = read_peer_contract_sources(root)
    assert peers[target] == transport
    assert _approval_callback_name(runner, peer_sources=peers) == "_render_approval_sync"

    with pytest.raises(
        ValueError, match="extracted approval generation/notify contract changed"
    ):
        _approval_callback_name(runner, peer_sources={})

    rewritten = {target: transport.replace(
        "turn._approval_notify_sync(data)",
        "presenter._render_approval_sync(data)",
    )}
    assert rewritten[target] != transport
    with pytest.raises(
        ValueError, match="extracted approval generation/notify contract changed"
    ):
        _approval_callback_name(runner, peer_sources=rewritten)


def test_admission_record_resolves_concrete_body_behind_overloads():
    """A pinned ``_record`` has overload stubs; only the real body may bind."""
    import ast

    from hermes_feishu_card import admission_completion as ac
    from hermes_feishu_card import admission_topology_0226 as top

    source = (
        b"from typing import overload\n"
        b"@overload\ndef _record(row: int) -> int: ...\n"
        b"@overload\ndef _record(row: None) -> None: ...\n"
        b"def _record(row):\n    return row\n"
    )
    compiled = compile(source, "admissions.py", "exec", dont_inherit=True)
    concrete = [
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "_record"
        and not node.decorator_list
    ]
    assert len(concrete) == 1
    assert ac._compiled_code(compiled, "_record").co_firstlineno == concrete[0].lineno
    assert top._expected_function_defaults(source, "_record", {}, "admissions.py") == ((), {})

    ambiguous = source + b"def _record(row): return row\n"
    assert top._function_node(ambiguous, "_record") is None
    with pytest.raises(StopIteration):
        ac._compiled_code(
            compile(ambiguous, "admissions.py", "exec", dont_inherit=True), "_record"
        )
    assert top._function_node("def f(): pass\ndef f(): pass\n", "f") is None


def test_v1002_admission_record_real_source_filters_overload_stubs():
    """The pinned source, not a hand-built snippet, must bind ``_record``."""
    import ast
    import hashlib
    import os
    from types import CodeType

    from hermes_feishu_card import admission_completion as ac
    from hermes_feishu_card import admission_topology_0226 as topology

    configured = os.environ.get("HFC_UPSTREAM_102_ROOT")
    if not configured:
        pytest.skip("v1.0.2 pinned source not supplied")
    root = Path(configured)
    relative = "persistence/sqlite/authority/admissions.py"
    source = (root / relative).read_bytes()
    assert hashlib.sha256(source).hexdigest() == topology.SOURCE_HASHES_102[
        "persistence.sqlite.authority.admissions"
    ]

    nodes = [
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "_record"
    ]
    assert [bool(node.decorator_list) for node in nodes] == [True, True, True, False]
    compiled = compile(source, str(root / relative), "exec", dont_inherit=True)
    candidates = [
        value for value in compiled.co_consts
        if isinstance(value, CodeType) and value.co_name == "_record"
    ]
    assert len(candidates) == 4
    assert all(ac._is_overload_stub_code(code) for code in candidates[:3])
    assert not ac._is_overload_stub_code(candidates[3])
    assert ac._compiled_code(compiled, "_record").co_firstlineno == nodes[3].lineno


def test_legacy_ellipsis_overload_bytecode_is_filtered_fail_closed(monkeypatch):
    """CPython 3.9-3.11 ``...`` stubs must be excluded without widening matches."""
    from types import SimpleNamespace

    from hermes_feishu_card import admission_completion as ac

    stub = next(
        value for value in compile(
            "def _record():\n    ...\n", "admissions.py", "exec", dont_inherit=True
        ).co_consts
        if hasattr(value, "co_code")
    )
    legacy_ellipsis = (
        ("LOAD_CONST", Ellipsis),
        ("POP_TOP", None),
        ("LOAD_CONST", None),
        ("RETURN_VALUE", None),
    )

    def instructions(shape):
        return iter([SimpleNamespace(opname=opname, argval=argval) for opname, argval in shape])

    monkeypatch.setattr(ac.dis, "get_instructions", lambda _code: instructions(legacy_ellipsis))
    assert ac._is_overload_stub_code(stub)

    monkeypatch.setattr(
        ac.dis,
        "get_instructions",
        lambda _code: instructions(legacy_ellipsis + (("LOAD_GLOBAL", "value"),)),
    )
    assert not ac._is_overload_stub_code(stub)


def test_v102_verified_binds_pinned_modules_and_rejects_loaded_drift(monkeypatch):
    """Exercise the real v1.0.2 cohort before and after optional imports."""
    from types import ModuleType
    import sys

    from hermes_feishu_card import admission_completion, admission_topology_0226 as topology
    from tests.integration.test_v0230_admission_sources import _build_modules
    from tests.integration.test_v0234_source_binding import _isolated_hermes_modules

    root = _pinned_v102_root()
    pair = topology.source_bytes_102(root)
    assert pair is not None
    modules = _build_modules(
        root,
        pair[1],
        functions=topology.FUNCTIONS_102,
        decorated=topology.DECORATED_102,
        sync_decorated=topology.SYNC_DECORATED_102,
    )
    required = set(pair[1]) - set(topology.OPTIONAL_MODULES_102)
    assert {
        "gateway.platforms.base",
        "gateway.platforms.base_post_delivery",
        "gateway.platforms.event",
        "gateway.run_turn_followup_ack",
        "gateway.session_authority",
        "gateway.session_ingress",
        "gateway.session_persistence",
        "gateway.session_producer_lifecycle",
    } <= required
    expected = (
        modules["gateway.session_ingress"],
        modules["gateway.session_authority"],
    )
    persistence = modules["gateway.session_persistence"].authority_persistence
    modules["gateway.session_ingress"].authority_persistence = persistence
    modules["gateway.session_authority"].authority_persistence = persistence

    with _isolated_hermes_modules(root):
        for name in sorted(required):
            monkeypatch.setitem(sys.modules, name, modules[name])
        lazy_names = (
            "gateway.session_automation",
            "gateway.session_settlement_recovery",
            "gateway.run_turn_runner_approval_transport",
            "persistence.sqlite.authority.admissions",
            "persistence.sqlite.authority._admission_store",
            "persistence.sqlite.authority.runtime",
            "persistence.sqlite.authority._runtime",
            "persistence.sqlite.authority._runtime_ends",
            "persistence.authority.vocabulary",
        )
        assert all(name not in sys.modules for name in lazy_names)
        assert admission_completion._verified() == expected
        verified = admission_completion._verified_with_mode()
        assert verified is not None and verified[:2] == expected and verified[2] is True

        authority = modules["gateway.session_authority"]
        original_authority_persistence = authority.authority_persistence
        authority.authority_persistence = lambda candidate: candidate.persistence
        assert admission_completion._verified() is None
        authority.authority_persistence = original_authority_persistence
        assert admission_completion._verified() == expected

        automation_name = "gateway.session_automation"
        automation = modules[automation_name]
        monkeypatch.setitem(sys.modules, automation_name, automation)
        assert admission_completion._verified() is None
        automation.authority_persistence = persistence
        assert admission_completion._verified() == expected
        automation.authority_persistence = lambda candidate: candidate.persistence
        assert admission_completion._verified() is None
        automation.authority_persistence = persistence
        original_admit = automation.admit_automation
        automation.admit_automation = lambda *args, **kwargs: None
        assert admission_completion._verified() is None
        automation.admit_automation = original_admit
        assert admission_completion._verified() == expected

        transport_name = "gateway.run_turn_runner_approval_transport"
        transport = modules[transport_name]
        monkeypatch.setitem(sys.modules, transport_name, transport)
        assert admission_completion._verified() == expected
        original_transport = transport.approval_transport
        transport.approval_transport = lambda turn: None
        assert admission_completion._verified() is None
        transport.approval_transport = original_transport
        assert admission_completion._verified() == expected

        settlement_name = "gateway.session_settlement_recovery"
        settlement = modules[settlement_name]
        monkeypatch.setitem(sys.modules, settlement_name, settlement)
        assert admission_completion._verified() is None
        settlement.authority_persistence = persistence
        assert admission_completion._verified() == expected
        original_drop = settlement.drop_producer_turn
        settlement.drop_producer_turn = lambda *args, **kwargs: None
        assert admission_completion._verified() is None
        settlement.drop_producer_turn = original_drop
        assert admission_completion._verified() == expected

        sqlite_prefix = "persistence.sqlite.authority."
        admissions = modules[sqlite_prefix + "admissions"]
        store = modules[sqlite_prefix + "_admission_store"]
        monkeypatch.setitem(sys.modules, admissions.__name__, admissions)
        monkeypatch.setitem(sys.modules, store.__name__, store)
        assert admission_completion._verified() is None
        admissions.store = store
        assert admission_completion._verified() == expected
        admissions.store = ModuleType("untrusted_admission_store")
        assert admission_completion._verified() is None
        admissions.store = store

        runtime = modules[sqlite_prefix + "runtime"]
        helper = modules[sqlite_prefix + "_runtime"]
        ends = modules[sqlite_prefix + "_runtime_ends"]
        for module in (runtime, helper, ends):
            monkeypatch.setitem(sys.modules, module.__name__, module)
        assert admission_completion._verified() is None
        admissions.refused = runtime.refused = helper.refused
        runtime._runtime_ends = ends
        assert admission_completion._verified() == expected
        runtime._runtime_ends = ModuleType("untrusted_runtime_ends")
        assert admission_completion._verified() is None
        runtime._runtime_ends = ends

        vocabulary_name = "persistence.authority.vocabulary"
        vocabulary = modules[vocabulary_name]
        monkeypatch.setitem(sys.modules, vocabulary_name, vocabulary)
        assert admission_completion._verified() is None
        store.retry_input = helper.retry_input = vocabulary.retry_input
        assert admission_completion._verified() == expected
        helper.retry_input = lambda payload: payload
        assert admission_completion._verified() is None
        helper.retry_input = vocabulary.retry_input
        assert admission_completion._verified() == expected
