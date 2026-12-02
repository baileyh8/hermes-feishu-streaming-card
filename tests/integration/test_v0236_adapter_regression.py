"""Regression coverage for v0.23.6 rendered sources and migrated config."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil

import pytest

from hermes_feishu_card import admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership, plugin_config_bytes as planner
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)


def _pinned_source() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_0236_ROOT")
    if not configured:
        pytest.skip("v0.23.6 pinned source not supplied")
    return Path(configured)


def test_rendered_adapter_stays_full_and_rejects_drift(tmp_path):
    source = _pinned_source()
    root = tmp_path / "source"
    names = {
        *DECOMPOSED_SOURCE_TARGETS,
        *DECOMPOSED_PEER_SOURCES,
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_0236),
    }
    for name in sorted(names):
        path = source / name
        if path.is_file():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    (root / "VERSION").write_text("v0.23.6\n", encoding="utf-8")

    original = {name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    rendered = decomposed_ownership.render(
        original, peer_sources=read_peer_contract_sources(root)
    )
    assert {name: hashlib.sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_0236
    )
    for name, raw in rendered.items():
        (root / name).write_bytes(raw)

    detection = detect_hermes(root)
    assert detection.version == "v0.23.6"
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True
    assert topology.source_bytes_0236(root) is not None

    target = root / "gateway/run_turn_persistence.py"
    baseline = target.read_bytes()
    target.write_bytes(baseline + b"\n# unowned change\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
        assert topology.source_bytes_0236(root) is None
    finally:
        target.write_bytes(baseline)
    assert detect_hermes(root).compatibility == "full"


def test_official_migrated_config_schema_56_is_admitted(tmp_path, monkeypatch):
    root = tmp_path / "hermes"
    root.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    class _Config:
        version = 56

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
        root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0236"]
    )
    for version in (54, 55, 57):
        config.version = version
        with pytest.raises(planner.ConfigBytesRefused) as caught:
            planner.verify_0226_admission(
                root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0236"]
            )
        assert caught.value.code == "upstream-migration-required"
