"""Pinned Hermes v1.1.1 detection, admission, rendering and launcher provenance."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from hermes_feishu_card import admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership, plugin, pm_dependency
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.plugin_config_bytes import (
    ConfigBytesRefused,
    FAMILIES,
    LAUNCH_SOURCES,
    verify_0226_admission,
    verify_family,
    verify_launch_sources,
)
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)


COMMIT_111 = "4f19896848cf7d09d934ec99c12f1c2e6c7de6ec"
FAMILY_111 = "pm-111"
OLD_FAMILY = "pm-110"
FILE_HASHES = {
    "gateway/platforms/base.py": "51bc2d1f26c7cc94c184a83c0551f1c5fa0e03da6dc2d33cf817d617ef642d8d",
    "gateway/run_turn.py": "82afced1ca3a1fc7fbaa8f8df852259021f55d6a2d06ca13ec43c7e6c907472a",
    "gateway/run_turn_runner.py": "f51fba3ae30f396725a2c8745d0a32525b83036d7ada68ae971d213ad972f4c9",
    "gateway/session_authority.py": "0a431a5544ee821b6ed287979addb0ed5b12c3829c5090184c022f4fdb1a5f20",
    "gateway/session_automation.py": "478ff470fd3ee77095ee686095bf08532bb65adf2aa143af3d255b4b4c2251d7",
    "gateway/session_ingress.py": "cd66483d1dd10334787ca9f7a39a988792c293edc02a975e70cdd1a974c0aa3a",
    "hermes_cli/config_defaults.py": "47a25727e7e6c47f6b6ac8fedd5e58890ad16bb09e481b756fd50773d0e62df5",
    "hermes_cli/default_plugins_ensure.py": "b0d6ef850a2fec216587eff005d6437f37ec46b24e84c9db4a8c1348cdb64336",
    "hermes_cli/main.py": "cba24f3349e614642d26e0bc86b12372e42225d27dfdbaf80077ee9f1eccfee3",
    "hermes_cli/runtime_state.py": "35fdbaedd5f7cefc35eb143f762dea82dec92188bc428c3cccb3d646299c8d7d",
}


def pinned_v111_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_111_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_111_PIN") == "1":
            pytest.fail("required v1.1.1 pinned source missing")
        pytest.skip("v1.1.1 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_111
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        actual = hashlib.sha256((root / relative_path).read_bytes()).hexdigest()
        assert actual == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    assert FAMILY_111 in FAMILIES and FAMILY_111 in LAUNCH_SOURCES
    names = set(FAMILIES[FAMILY_111]) | set(LAUNCH_SOURCES[FAMILY_111])
    for name in sorted(names):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def _copy_rendered_sources(source: Path, destination: Path) -> None:
    names = {
        name.replace(".", "/") + ".py"
        for attribute, mapping in vars(topology).items()
        if attribute.startswith("SOURCE_HASHES") and isinstance(mapping, dict)
        for name in mapping
    }
    names.update(DECOMPOSED_SOURCE_TARGETS)
    names.update(DECOMPOSED_PEER_SOURCES)
    for name in sorted(names):
        origin = source / name
        if not origin.is_file():
            continue
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origin, target)
    peers = read_peer_contract_sources(destination)
    originals = {
        name: (destination / name).read_bytes()
        for name in DECOMPOSED_SOURCE_TARGETS
        if (destination / name).is_file()
    }
    rendered = decomposed_ownership.render(originals, peer_sources=peers)
    for name, raw in rendered.items():
        (destination / name).write_bytes(raw)
    (destination / "VERSION").write_text("v1.1.1\n", encoding="utf-8")


def test_v111_detection_writer_and_launcher_bind_official_source(tmp_path):
    root = pinned_v111_root()
    detection = detect_hermes(root)
    assert detection.version.endswith("v1.1.1")  # release tag or its canary alias
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    assert FAMILY_111 in FAMILIES and FAMILY_111 in LAUNCH_SOURCES
    assert {
        "hermes_cli/main.py",
        "hermes_cli/runtime_state.py",
        "hermes_cli/default_plugins_ensure.py",
    } <= set(LAUNCH_SOURCES[FAMILY_111])
    assert {
        "gateway/session_authority.py",
        "hermes_cli/config_defaults.py",
        "hermes_cli/plugins_cmd.py",
    } <= set(FAMILIES[FAMILY_111])

    from hermes_feishu_card.install import _writer_111

    assert _writer_111.COMMIT == COMMIT_111
    assert _writer_111.FAMILY_SOURCES == FAMILIES[FAMILY_111]
    assert _writer_111.LAUNCH_SOURCES == LAUNCH_SOURCES[FAMILY_111]

    verify_family(root, FAMILY_111)
    assert verify_launch_sources(root) == FAMILY_111
    assert verify_launch_sources(root, family=FAMILY_111) == FAMILY_111
    plugin._verify_official_enable_source(root, family=FAMILY_111)

    assert OLD_FAMILY in FAMILIES and OLD_FAMILY in LAUNCH_SOURCES
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, OLD_FAMILY)
    with pytest.raises(ConfigBytesRefused):
        verify_launch_sources(root, family=OLD_FAMILY)
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-unknown")
    with pytest.raises(ConfigBytesRefused) as unknown:
        verify_launch_sources(root, family="pm-unknown")
    assert unknown.value.code == "launch-family-unknown"

    writer = tmp_path / "writer"
    _copy_family_sources(root, writer)
    assert verify_launch_sources(writer) == FAMILY_111
    target = writer / "hermes_cli/main.py"
    initial = target.read_bytes()
    target.write_bytes(initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer, family=FAMILY_111)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == "hermes_cli/main.py"
    finally:
        target.write_bytes(initial)
    assert verify_launch_sources(writer) == FAMILY_111

    family_target = writer / "gateway/session_authority.py"
    family_initial = family_target.read_bytes()
    family_target.write_bytes(family_initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused):
            verify_family(writer, FAMILY_111)
    finally:
        family_target.write_bytes(family_initial)
    assert verify_family(writer, FAMILY_111) is None


def test_v111_rendered_sources_stay_full_and_reject_drift(tmp_path):
    source = pinned_v111_root()
    assert detect_hermes(source).compatibility == "full"

    root = tmp_path / "rendered"
    _copy_rendered_sources(source, root)
    detection = detect_hermes(root)
    assert detection.version == "v1.1.1"
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    target = root / "gateway/run_turn_persistence.py"
    baseline = target.read_bytes()
    target.write_bytes(baseline + b"\n# unowned change\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
    finally:
        target.write_bytes(baseline)
    assert detect_hermes(root).compatibility == "full"


def test_v111_official_enable_routes_verified_source_and_rejects_drift(tmp_path, monkeypatch):
    source = pinned_v111_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root) == FAMILY_111

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 61\nplugins: {}\n"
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

    calls = []

    def verified_launch(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(plugin.subprocess, "run", verified_launch)
    assert plugin._run_official_enable(binding) == 0
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv[0] == str(python)
    assert argv[5] == plugin._OFFICIAL_ENABLE_BOOTSTRAP
    assert argv[6] == str(root)
    assert argv[-4:] == ["plugins", "enable", plugin.PLUGIN_KEY, "--no-allow-tool-override"]
    assert kwargs["cwd"] == str(root)
    assert kwargs["env"]["HERMES_INSTALL_ROOT"] == str(root)
    assert kwargs["env"]["HERMES_HOME"] == str(home)
    assert kwargs["env"]["HERMES_DISABLE_LAZY_INSTALLS"] == "1"

    target = root / "hermes_cli/main.py"
    original = target.read_bytes()
    target.write_bytes(b"# unowned replacement\n")
    try:
        with pytest.raises(plugin.PluginConfigRefused) as caught:
            plugin._run_official_enable(binding)
        assert "launch-source-drift:hermes_cli/main.py" in str(caught.value)
        assert len(calls) == 1
        assert config.read_bytes() == before
    finally:
        target.write_bytes(original)


def test_v111_pm_dependency_revalidates_backend_proof(tmp_path, monkeypatch):
    from hermes_feishu_card.install import config_backend_0226, plugin_config_bytes

    root = pinned_v111_root()
    assert FAMILY_111 in FAMILIES
    sources = FAMILIES[FAMILY_111]
    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    config.write_bytes(b"_config_version: 61\nplugins: {}\n")

    backend_calls = []

    def verify_backend(*args, **kwargs):
        backend_calls.append((args, kwargs))
        return object()

    monkeypatch.setattr(config_backend_0226, "verify_file_backend", verify_backend)
    verify_0226_admission(root, Path(sys.executable), home, sources=sources)
    assert len(backend_calls) == 1
    assert backend_calls[0][1]["sources"] == sources

    config.write_bytes(b"_config_version: 60\nplugins: {}\n")
    with pytest.raises(ConfigBytesRefused) as caught:
        verify_0226_admission(root, Path(sys.executable), home, sources=sources)
    assert caught.value.code == "upstream-migration-required"
    assert len(backend_calls) == 1

    calls = []

    def verify(file_root, python, file_home, *, before=None, sources=None):
        calls.append(sources)
        return object()

    monkeypatch.setattr(plugin_config_bytes, "verify_0226_admission", verify)
    assert pm_dependency._verify_observer_writer_before_admission(root) == FAMILY_111
    assert pm_dependency._verify_observer_writer_before_admission(
        root, family=FAMILY_111
    ) == FAMILY_111
    assert calls == [FAMILIES[FAMILY_111], FAMILIES[FAMILY_111]]
