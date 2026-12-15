"""Pinned Hermes v1.0.2 detection, admission, launcher and installer contracts.

The exact upstream checkout is supplied by the CI gate through
``HFC_UPSTREAM_102_ROOT``.  A local run without that fixture skips; an explicit
``HFC_REQUIRE_1002_PIN=1`` turns the missing fixture into a failure.  Negative
controls always operate on a private copy and never mutate the pinned tree.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from hermes_feishu_card.install import plugin, pm_dependency
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.plugin_config_bytes import (
    ConfigBytesRefused,
    FAMILIES,
    LAUNCH_SOURCES,
    verify_family,
    verify_launch_sources,
)


COMMIT_1002 = "750c82d8c6ea29fe0d431cd71d4baef86692eb64"
ENV_1002 = "HFC_UPSTREAM_102_ROOT"
REQUIRE_1002 = "HFC_REQUIRE_1002_PIN"
OLD_FAMILY = "pm-0236"

# Identity of the reviewed official tag.  Detection must not accept a nearby
# branch, a dirty checkout or a different release that happens to share some
# gateway anchors.
FILE_HASHES = {
    "gateway/run.py": "127c43dc60c96597be43ad519530b607a539ec15fb736d546cf0e3e94e392271",
    "gateway/session_ingress.py": "1ef49e28cb5a215ae3144148e4d15faf32d3cf1aed41a79e4407f1b6bd906ab4",
    "gateway/session_authority.py": "4c61c4bdd433fe7f500399552cb10c8ab896188a407e869d4e1be6d2332e57db",
    "gateway/platforms/base.py": "a71c6219891569b6dd9988b07f13f312027ba439d0471703636082e0b25a6abd",
    "gateway/session_automation.py": "a07ff3f3ef9e725d1f3a0beebf559302cf5145e872805d46e7858fee1713e16a",
    "gateway/run_turn_runner.py": "ef403e21001fbfb3a0d8368f8586aaa014aed6cd45da0f48ce8e7286a8fc445d",
    "hermes_cli/main.py": "f2e6cfa74592e97b9ca668c13b8280194bc58647e75ed70b3efcb958b8c85c8c",
    "hermes_cli/__init__.py": "980efcc4bd80193e3258b85df02262e39de771352db445c7f3cad56bf6b41eb4",
    "hermes_cli/config.py": "7cf70f432df07a776094216f7e90dc2ece2f0eb3b7c403a51134977f52b50be1",
    "hermes_cli/plugins_cmd.py": "0026d31df04e7a965e0db172893d05afae69a61c9563cc2fb1365b2075a833c3",
    "hermes_cli/plugins_admission.py": "dab5e07ff353cdd5ac12be8dbc835157c53716f1241cd4bbef3afcf1f38a8c45",
    "hermes_cli/config_worker_save.py": "bc5f5b7c0b7b675da8d66e1c30b048c8ad58e55c3e620e6884d0b0e079273d64",
    "persistence/authority/vocabulary.py": "d744840c65b955cb117182a5abbc57bbe8e6211dd75aae40aadf27ad07fea328",
    "persistence_assembly.py": "595f113e58b7ca8bc7c5c52f070c2a5db4ce2fb5812760d1d263c8ff9bd2641b",
}


def pinned_v1002_root() -> Path:
    configured = os.environ.get(ENV_1002)
    if not configured:
        if os.environ.get(REQUIRE_1002) == "1":
            pytest.fail("required v1.0.2 pinned source missing")
        pytest.skip("v1.0.2 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == COMMIT_1002, (head, COMMIT_1002)
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        assert hashlib.sha256((root / relative_path).read_bytes()).hexdigest() == expected, relative_path
    return root


def _selected_family(root: Path) -> str:
    selected = verify_launch_sources(root)
    assert selected in FAMILIES
    assert selected != OLD_FAMILY
    verify_family(root, selected)
    assert verify_launch_sources(root, family=selected) == selected
    return selected


def _copy_family_sources(source: Path, destination: Path, family: str) -> None:
    for name in sorted(set(FAMILIES[family]) | set(LAUNCH_SOURCES[family])):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def _launch_probe_file(family: str) -> str:
    expected = LAUNCH_SOURCES[family]
    if "hermes_cli/main.py" in expected:
        return "hermes_cli/main.py"
    return sorted(expected)[0]


def test_v1002_detection_admission_and_verified_launcher_bind_official_source():
    root = pinned_v1002_root()
    detection = detect_hermes(root)
    assert detection.version == "v1.0.2"
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    selected = _selected_family(root)

    # The old family and an unknown source remain refused; a new source cannot
    # silently inherit an older writer contract.
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, OLD_FAMILY)
    with pytest.raises(ConfigBytesRefused):
        verify_launch_sources(root, family=OLD_FAMILY)
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-unknown")
    with pytest.raises(ConfigBytesRefused):
        verify_launch_sources(root, family="pm-unknown")


def test_v1002_registered_writer_and_launch_sources_reject_drift(tmp_path):
    root = pinned_v1002_root()
    family = _selected_family(root)
    writer = tmp_path / "writer"
    _copy_family_sources(root, writer, family)
    assert verify_launch_sources(writer) == family

    launch_name = _launch_probe_file(family)
    target = writer / launch_name
    original = target.read_bytes()
    target.write_bytes(original + b"\n# unowned drift\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == launch_name
    finally:
        target.write_bytes(original)
    assert verify_launch_sources(writer) == family

    writer_name = sorted(FAMILIES[family])[0]
    writer_target = writer / writer_name
    writer_original = writer_target.read_bytes()
    writer_target.write_bytes(writer_original + b"\n# unowned drift\n")
    try:
        with pytest.raises(ConfigBytesRefused):
            verify_family(writer, family)
    finally:
        writer_target.write_bytes(writer_original)
    assert verify_family(writer, family) is None


def test_v1002_pm_admission_reproves_backend_sources_for_new_family(monkeypatch):
    root = pinned_v1002_root()
    family = _selected_family(root)
    calls = []

    def backend_proof(*args, **kwargs):
        calls.append((args, kwargs))
        return object()

    monkeypatch.setattr(
        "hermes_feishu_card.install.plugin_config_bytes.verify_0226_admission",
        backend_proof,
    )
    selected = pm_dependency._verify_observer_writer_before_admission(
        root,
        family=family,
        python=Path(sys.executable),
        home=root,
    )
    assert selected == family
    assert len(calls) == 1
    _args, kwargs = calls[0]
    assert kwargs["sources"] == FAMILIES[family]


def test_v1002_installer_normal_entry_rejects_launcher_drift(tmp_path, monkeypatch):
    source = pinned_v1002_root()
    family = _selected_family(source)
    root = tmp_path / "checkout"
    _copy_family_sources(source, root, family)
    assert verify_launch_sources(root) == family

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 56\nplugins: {}\n"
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
        pytest.fail("drifted launch source reached the official CLI")

    monkeypatch.setattr(plugin.subprocess, "run", unexpected_launch)
    launch_name = _launch_probe_file(family)
    target = root / launch_name
    original = target.read_bytes()
    target.write_bytes(b"# unowned replacement\n")
    try:
        with pytest.raises(plugin.PluginConfigRefused) as caught:
            plugin._run_official_enable(binding)
        assert "launch-source-drift:" + launch_name in str(caught.value)
        assert config.read_bytes() == before
    finally:
        target.write_bytes(original)
