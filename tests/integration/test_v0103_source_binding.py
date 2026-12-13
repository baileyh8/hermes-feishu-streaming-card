"""Hermes v1.0.3 admission cohort: source binding, seam and install contracts.

Exact upstream checkouts may be supplied with HFC_UPSTREAM_0103_ROOT. Negative
controls use a private copy of the relevant sources and never mutate the
pinned checkout. v1.0.3 moved the final `_send` callback out of base.py into
gateway.platforms.base_delivery_ledger.send_ledgered_final, so the rendered
contract re-inlines that bracket: the roundtrip test proves the patched bytes
are exactly reversible and that a drifted peer refuses the patch.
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
from hermes_feishu_card.install import base_contracts, decomposed_ownership, patcher
from hermes_feishu_card.install.admission_extraction import (
    apply as seam_apply,
    remove as seam_remove,
    _anchor as seam_anchor,
)
from hermes_feishu_card.install.base_contracts import (
    _delegated_ledger_parts,
    _find_exact_base_process_method,
)
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)
from tests.integration.test_v0230_admission_sources import _build_modules


ENV_0103 = "HFC_UPSTREAM_0103_ROOT"
REQUIRE_ENV = "HFC_REQUIRE_0103_PIN"
COMMIT_0103 = "0d1146454c1f98757ec420f14ab480c29dc8367e"
LEDGER_PEER = "gateway/platforms/base_delivery_ledger.py"
# Spot checks double as the fixture-vs-constant agreement: every digest here is
# the topology table's own value for that module.
FILE_HASHES = {
    "gateway/platforms/base.py": topology.SOURCE_HASHES_0103["gateway.platforms.base"],
    "gateway/platforms/base_delivery_ledger.py": topology.SOURCE_HASHES_0103[
        "gateway.platforms.base_delivery_ledger"
    ],
    "gateway/session_ingress.py": topology.SOURCE_HASHES_0103["gateway.session_ingress"],
    "gateway/session_authority.py": topology.SOURCE_HASHES_0103["gateway.session_authority"],
    "gateway/run_turn_runner.py": topology.SOURCE_HASHES_0103["gateway.run_turn_runner"],
    "persistence/sqlite/authority/_admission_store.py": topology.SOURCE_HASHES_0103[
        "persistence.sqlite.authority._admission_store"
    ],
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


def pinned_v0103_root() -> Path:
    configured = os.environ.get(ENV_0103)
    if not configured:
        if os.environ.get(REQUIRE_ENV) == "1":
            pytest.fail("required v1.0.3 pinned source missing")
        pytest.skip("v1.0.3 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == COMMIT_0103, (head, COMMIT_0103)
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
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_0103),
    }
    for name in sorted(names):
        source = root / name
        if source.is_file():
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


def test_v0103_tag_detects_full_with_admission_and_exact_base():
    root = pinned_v0103_root()
    detection = detect_hermes(root)
    assert "1.0.3" in detection.version
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True


def test_v0103_cohort_tables_and_function_lists_bind_the_pinned_sources():
    root = pinned_v0103_root()
    assert any(cohort is topology.CORE_HASHES_0103 for cohort in admission_completion.SOURCE_COHORTS)
    assert topology.SOURCE_HASHES_0103 in topology.TOPOLOGY_HASHES
    assert len(topology.SOURCE_HASHES_0103) == len(topology.SOURCE_HASHES_0236) == 47
    # Exactly the 18 drifted closure files move; the rest keep v1.0.2 bytes.
    drifted = {
        name for name, digest in topology.SOURCE_HASHES_0103.items()
        if topology.SOURCE_HASHES_0102.get(name) != digest
    }
    assert len(drifted) == 18
    assert "gateway.platforms.base_delivery_ledger" in drifted
    # The Base extraction seam body still hashes to the 0232 footer_caption
    # variant in v1.0.3, so admission_extraction needs no new anchor.
    base_text = (root / "gateway/platforms/base.py").read_text(encoding="utf-8")
    assert seam_anchor(base_text) == "footer_caption"
    patched = seam_apply(base_text)
    assert seam_remove(patched) == base_text
    assert seam_apply(seam_remove(base_text)) == patched

    assert "persistence.sqlite.authority.admissions" in topology.FUNCTIONS_0103
    for module, qualified_names in topology.FUNCTIONS_0103.items():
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
            assert len(nodes) == 1, (module, qualified)


def test_v0103_admission_rejects_per_file_hash_drift(tmp_path):
    root = pinned_v0103_root()
    copy = tmp_path / "clean"
    _copy_detect_tree(root, copy)
    assert detect_hermes(copy).compatibility == "full"
    assert topology.source_bytes_0103(copy) is not None

    for module in sorted(topology.SOURCE_HASHES_0103):
        relative = module.replace(".", "/") + ".py"
        target = copy / relative
        original = target.read_bytes()
        target.write_bytes(original + b"\n# unowned drift\n")
        try:
            assert topology.source_bytes_0103(copy) is None, relative
            if module in DRIFT_REFUSES_DETECTION:
                detection = detect_hermes(copy)
                assert detection.capabilities["admission_completion"] is False, relative
                assert detection.compatibility != "full", relative
        finally:
            target.write_bytes(original)
    assert detect_hermes(copy).compatibility == "full"


def test_v0103_installed_topology_validates_rendered_bytes_and_bindings(tmp_path, monkeypatch):
    root = pinned_v0103_root()
    copy = tmp_path / "installed"
    _copy_detect_tree(root, copy)
    originals = {name: (copy / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    peers = read_peer_contract_sources(copy)
    rendered = decomposed_ownership.render(originals, peer_sources=peers)
    assert {name: sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_0103
    )
    for name, raw in rendered.items():
        (copy / name).write_bytes(raw)
    assert detect_hermes(copy).compatibility == "full"
    assert detect_hermes(copy).capabilities["admission_completion"] is True

    # The rendered pass needs the peer-identity tuple: base.py's hook removal
    # only restores the pinned bytes through read_peer_contract_sources, and
    # the v1.0.3 peer digest must be the accepted one.
    pair = topology.source_bytes_0103(copy)
    assert pair is not None
    clean_base = originals["gateway/platforms/base.py"]
    assert decomposed_ownership._remove_target(
        "gateway/platforms/base.py", rendered["gateway/platforms/base.py"],
        peer_sources=read_peer_contract_sources(copy),
    ) == clean_base

    modules = _build_modules(
        copy, pair[1], functions=topology.FUNCTIONS_0103,
        decorated=topology.DECORATED_0103, sync_decorated=topology.SYNC_DECORATED_0103,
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


def test_v0103_base_patch_reinlines_delegated_bracket_and_roundtrips(tmp_path):
    root = pinned_v0103_root()
    copy = tmp_path / "roundtrip"
    _copy_detect_tree(root, copy)
    peers = read_peer_contract_sources(copy)
    original = (copy / "gateway/platforms/base.py").read_text(encoding="utf-8")

    # The exact v1.0.3 shape: base.py delegates, the peer owns the callback.
    assert "return await send_ledgered_final(" in original
    tree = ast.parse(original)
    cls = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "BasePlatformAdapter"
    )
    ledger = next(
        node for node in cls.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "send_final_ledgered"
    )
    assert _delegated_ledger_parts(ledger) is None
    peer = peers[LEDGER_PEER]
    assert "async def send_ledgered_final(" in peer
    assert "async def _send(delivery_adapter" in peer

    patched = patcher.apply_base_patch(original, peer_sources=peers)
    assert patcher.remove_base_patch(patched, peer_sources=peers) == original
    compile(patched, "gateway/platforms/base.py", "exec")
    # The rendered seam re-inlines Hermes' own bracket exactly once.
    assert patched.count("from gateway.platforms.base_delivery_ledger import ledger_bracket") == 1
    assert patched.count("return await ledger_bracket(self, event, session_key") == 1
    assert patched.count(patcher.EXACT_BASE_FINAL_DELIVERY_PATCH_BEGIN) == 1

    # A drifted peer means the callback body is no longer the verified one.
    drifted = peer.replace(
        "send_metadata = delivery_adapter._final_delivery_metadata(event.source, metadata or {})",
        "send_metadata = metadata or {}",
    )
    assert drifted != peer
    with pytest.raises(ValueError):
        patcher.apply_base_patch(original, peer_sources={**peers, LEDGER_PEER: drifted})

    # The process split contract is unchanged but still strict.
    process = _find_exact_base_process_method(tree)
    assert process.name == "_process_message_in_task"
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


def test_v0103_ledger_peer_digest_is_pinned_to_the_v0103_body():
    root = pinned_v0103_root()
    peers = read_peer_contract_sources(root)
    digest = sha256(peers[LEDGER_PEER].encode("utf-8")).hexdigest()
    assert base_contracts._VERIFIED_DELIVERY_LEDGER_SHA256[digest] == "0103"
