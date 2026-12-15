"""Hermes v1.0.2 admission cohort: source binding, seam and install contracts.

Exact upstream checkouts may be supplied with HFC_UPSTREAM_0102_ROOT. Negative
controls use a private copy of the relevant sources and never mutate the
pinned checkout. The rendered-install cases exercise the peer-identity peer
contract in admission_topology._read_023_set_sources: registering a cohort
without extending that tuple keeps every clean-checkout test green while the
rendered install is rejected, so the rendered path is asserted explicitly.
"""
from __future__ import annotations

import ast
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from hermes_feishu_card import admission_completion, admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership, patcher
from hermes_feishu_card.install.admission_extraction import (
    _SOURCE_0232,
    apply as seam_apply,
    remove as seam_remove,
    _anchor as seam_anchor,
)
from hermes_feishu_card.install.base_contracts import _find_exact_base_process_method
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)
from tests.integration.test_v0230_admission_sources import _build_modules


ENV_0102 = "HFC_UPSTREAM_0102_ROOT"
REQUIRE_ENV = "HFC_REQUIRE_0102_PIN"
COMMIT_0102 = "750c82d8c6ea29fe0d431cd71d4baef86692eb64"
# Spot checks double as the fixture-vs-constant agreement: every digest here is
# the topology table's own value for that module.
FILE_HASHES = {
    "gateway/platforms/base.py": topology.SOURCE_HASHES_0102["gateway.platforms.base"],
    "gateway/session_ingress.py": topology.SOURCE_HASHES_0102["gateway.session_ingress"],
    "gateway/session_authority.py": topology.SOURCE_HASHES_0102["gateway.session_authority"],
    "gateway/run_turn_runner.py": topology.SOURCE_HASHES_0102["gateway.run_turn_runner"],
    "persistence/sqlite/authority/_admission_store.py": topology.SOURCE_HASHES_0102["persistence.sqlite.authority._admission_store"],
}
DRIFT_REFUSES_DETECTION = frozenset({
    "gateway.session_ingress",
    "gateway.session_authority",
    "gateway.session_persistence",
    "persistence_assembly",
    "persistence.core.context",
    "persistence.authority.admissions",
    "persistence.authority.runtime",
    "persistence.authority.vocabulary",
    "persistence.sqlite._backend",
    "persistence.sqlite.authority.admissions",
    "persistence.sqlite.authority.runtime",
    "persistence.sqlite.authority._admission_store",
    "persistence.sqlite.authority._runtime",
    "persistence.sqlite.authority._runtime_ends",
})


def pinned_v0102_root() -> Path:
    configured = os.environ.get(ENV_0102)
    if not configured:
        if os.environ.get(REQUIRE_ENV) == "1":
            pytest.fail("required v1.0.2 pinned source missing")
        pytest.skip("v1.0.2 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == COMMIT_0102, (head, COMMIT_0102)
    assert subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], text=True, timeout=10
    ) == ""
    for relative_path, expected in FILE_HASHES.items():
        digest = sha256((root / relative_path).read_bytes()).hexdigest()
        assert digest == expected, relative_path
    return root


def _copy_detect_tree(root: Path, dest: Path) -> None:
    names = {
        *DECOMPOSED_SOURCE_TARGETS,
        *DECOMPOSED_PEER_SOURCES,
        "VERSION",
        "hermes_cli/__init__.py",
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_0102),
    }
    for name in sorted(names):
        source = root / name
        if source.is_file():
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


def test_v0102_tag_detects_full_with_admission_and_exact_base():
    root = pinned_v0102_root()
    detection = detect_hermes(root)
    assert detection.version in ("v1.0.2", "1.0.2")
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True


def test_v0102_cohort_tables_and_function_lists_bind_the_pinned_sources():
    root = pinned_v0102_root()
    assert any(cohort is topology.CORE_HASHES_0102 for cohort in admission_completion.SOURCE_COHORTS)
    assert topology.SOURCE_HASHES_0102 in topology.TOPOLOGY_HASHES
    # v1.0.2 keeps the v0.23.6 closure and adds the approval transport peer,
    # which upstream's v5.0.36 pm-102 cohort pins as an optional module.
    assert len(topology.SOURCE_HASHES_0102) == len(topology.SOURCE_HASHES_0236) + 1
    # The Base extraction seam body still hashes to the 0232 footer_caption
    # variant in v1.0.2, so admission_extraction needs no new anchor.
    base_text = (root / "gateway/platforms/base.py").read_text(encoding="utf-8")
    assert seam_anchor(base_text) == "footer_caption"
    patched = seam_apply(base_text)
    assert seam_remove(patched) == base_text
    assert seam_apply(seam_remove(base_text)) == patched

    # Every registered function resolves to exactly one implementation in the
    # pinned sources. v1.0.x declares _record three times under @overload
    # before the real body, so ``...`` stubs do not count as implementations.
    def implementations(nodes):
        return [
            node for node in nodes
            if not (
                len(node.body) == 1
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and node.body[0].value.value is Ellipsis
            )
        ]

    for module, qualified_names in topology.FUNCTIONS_0102.items():
        tree = ast.parse((root / (module.replace(".", "/") + ".py")).read_text(encoding="utf-8"))
        for qualified in qualified_names:
            owner, _, name = qualified.rpartition(".")
            scopes = (
                [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == owner]
                if owner else [tree]
            )
            assert len(scopes) == 1, (module, qualified)
            nodes = [
                n for n in ast.walk(scopes[0])
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name
            ]
            assert len(implementations(nodes)) == 1, (module, qualified)


def test_v0102_admission_rejects_per_file_hash_drift(tmp_path):
    root = pinned_v0102_root()
    copy = tmp_path / "clean"
    _copy_detect_tree(root, copy)
    assert detect_hermes(copy).compatibility == "full"
    assert topology.source_bytes_0102(copy) is not None

    for module in sorted(topology.SOURCE_HASHES_0102):
        relative = module.replace(".", "/") + ".py"
        target = copy / relative
        original = target.read_bytes()
        target.write_bytes(original + b"\n# unowned drift\n")
        try:
            assert topology.source_bytes_0102(copy) is None, relative
            if module in DRIFT_REFUSES_DETECTION:
                detection = detect_hermes(copy)
                assert detection.capabilities["admission_completion"] is False, relative
                assert detection.compatibility != "full", relative
        finally:
            target.write_bytes(original)
    assert detect_hermes(copy).compatibility == "full"


def test_v0102_installed_topology_validates_rendered_bytes_and_bindings(tmp_path, monkeypatch):
    root = pinned_v0102_root()
    copy = tmp_path / "installed"
    _copy_detect_tree(root, copy)
    originals = {name: (copy / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    rendered = decomposed_ownership.render(originals, peer_sources=read_peer_contract_sources(copy))
    assert {name: sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_0102
    )
    for name, raw in rendered.items():
        (copy / name).write_bytes(raw)
    assert detect_hermes(copy).compatibility == "full"
    assert detect_hermes(copy).capabilities["admission_completion"] is True

    # The rendered pass needs the peer-identity tuple: base.py's hook removal
    # only restores the pinned bytes through read_peer_contract_sources.
    pair = topology.source_bytes_0102(copy)
    assert pair is not None
    clean_base = originals["gateway/platforms/base.py"]
    assert decomposed_ownership._remove_target(
        "gateway/platforms/base.py", rendered["gateway/platforms/base.py"],
        peer_sources=read_peer_contract_sources(copy),
    ) == clean_base

    modules = _build_modules(
        copy, pair[1], functions=topology.FUNCTIONS_0102,
        decorated=topology.DECORATED_0102, sync_decorated=topology.SYNC_DECORATED_0102,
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

    # Swapping the persistence binding must fail closed.
    modules["gateway.session_authority"].authority_persistence = lambda authority: authority.persistence
    assert admission_completion._verified_with_mode() is None
    modules["gateway.session_authority"].authority_persistence = persistence
    assert admission_completion._verified_with_mode() is not None


def test_v0102_base_patch_roundtrip_and_process_split_contract(tmp_path):
    root = pinned_v0102_root()
    copy = tmp_path / "roundtrip"
    _copy_detect_tree(root, copy)
    peers = read_peer_contract_sources(copy)
    original = (copy / "gateway/platforms/base.py").read_text(encoding="utf-8")
    patched = patcher.apply_base_patch(original, peer_sources=peers)
    assert patcher.remove_base_patch(patched, peer_sources=peers) == original

    tree = ast.parse(original)
    process = _find_exact_base_process_method(tree)
    assert process.name == "_process_message_in_task"
    cls = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "BasePlatformAdapter"
    )
    assert sum(
        1 for node in cls.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "_process_message_background"
    ) == 1

    # The wrapper matched the verified prefetch shape but the split target is
    # gone: that is an unknown layout, not a legacy one. Fail closed.
    drifted_tree = ast.parse(original)
    drifted_cls = next(
        node for node in drifted_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "BasePlatformAdapter"
    )
    drifted_cls.body = [
        node for node in drifted_cls.body
        if not (isinstance(node, ast.AsyncFunctionDef) and node.name == "_process_message_in_task")
    ]
    with pytest.raises(ValueError):
        _find_exact_base_process_method(drifted_tree)


def test_v0102_approval_transport_accepts_annotated_variant_and_refuses_unknown():
    root = pinned_v0102_root()
    runner = (root / "gateway/run_turn_runner.py").read_text(encoding="utf-8")
    peers = read_peer_contract_sources(root)
    target = "gateway/run_turn_runner_approval_transport.py"
    assert patcher._approval_callback_name(runner, peer_sources=peers) == "_render_approval_sync"
    # Both verified transports stay accepted; an unknown body refuses.
    assert len(patcher._verified_transport_bodies()) == 2
    mutated = peers[target].replace(
        "notify.background_notify = background_notify",
        "notify.background_notify = None",
    )
    with pytest.raises(ValueError):
        patcher._approval_callback_name(runner, peer_sources={**peers, target: mutated})
