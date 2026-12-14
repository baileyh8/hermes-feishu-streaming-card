"""v1.0.3 rendered decomposed adapter stays full and rejects source drift."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from hermes_feishu_card import admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)


COMMIT_103 = "0d1146454c1f98757ec420f14ab480c29dc8367e"


def _pinned_source() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_103_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_103_PIN") == "1":
            pytest.fail("required v1.0.3 pinned source missing")
        pytest.skip("v1.0.3 pinned source not supplied")
    root = Path(configured)
    assert subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip() == COMMIT_103
    return root


def test_v103_rendered_adapter_stays_full_and_rejects_drift(tmp_path):
    source = _pinned_source()
    root = tmp_path / "source"
    names = {
        *DECOMPOSED_SOURCE_TARGETS,
        *DECOMPOSED_PEER_SOURCES,
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_103),
    }
    for name in sorted(names):
        path = source / name
        if path.is_file():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    (root / "VERSION").write_text("v1.0.3\n", encoding="utf-8")

    original = {name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    rendered = decomposed_ownership.render(
        original, peer_sources=read_peer_contract_sources(root)
    )
    assert {name: hashlib.sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_103
    )
    for name, raw in rendered.items():
        (root / name).write_bytes(raw)

    detection = detect_hermes(root)
    assert detection.version == "v1.0.3"
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True
    assert topology.source_bytes_103(root) is not None

    target = root / "gateway/run_turn_persistence.py"
    baseline = target.read_bytes()
    target.write_bytes(baseline + b"\n# unowned change\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
        assert topology.source_bytes_103(root) is None
    finally:
        target.write_bytes(baseline)
    assert detect_hermes(root).compatibility == "full"
