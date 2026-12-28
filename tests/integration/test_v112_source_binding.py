"""Pinned Hermes v1.1.2 detection, admission, rendering and launcher provenance."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from hermes_feishu_card import admission_completion
from hermes_feishu_card import admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership, plugin, pm_dependency
from hermes_feishu_card.install.detect import _detect_admission_completion, detect_hermes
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


COMMIT_112 = "d8778557d325ba4ad5c7da02ec9717c7e7b72e66"
ENV_112 = "HFC_UPSTREAM_112_ROOT"
REQUIRE_112 = "HFC_REQUIRE_112_PIN"
FAMILY_112 = "pm-112"
OLD_FAMILY = "pm-108"
FILE_HASHES = {
    "gateway/platforms/base.py": "51bc2d1f26c7cc94c184a83c0551f1c5fa0e03da6dc2d33cf817d617ef642d8d",
    "gateway/run_turn.py": "82afced1ca3a1fc7fbaa8f8df852259021f55d6a2d06ca13ec43c7e6c907472a",
    "gateway/run_turn_runner.py": "39df8224c7b4219202862ff1400d649937c4c474ef5da37bb8d25c6a1c2f0201",
    "gateway/session_authority.py": "bad0dd53f22f341f46215bdde476b8aadd9cd0d1ffafd2feece69900cd106d7a",
    "gateway/session_automation.py": "be01347967dea492bce3382d4d7d8bcf0a24cebded16000c9c3148c375735d6f",
    "gateway/session_ingress.py": "483925a19df04e9ac4fb1b0b882d52e1b9c01fcb178e1ff688c89dfa42d1e5ad",
    "hermes_cli/config_defaults.py": "31b1d40f627ec914702a3f623ab2df3cc5697fc0b655c26c21cbcc04caef4c6c",
    "hermes_cli/default_plugins_ensure.py": "b0d6ef850a2fec216587eff005d6437f37ec46b24e84c9db4a8c1348cdb64336",
    "hermes_cli/main.py": "2498dc2563e4a7fb8aa6f3936c8e6774a52488ab706ba66e12bf9469527608bb",
    "hermes_cli/runtime_state.py": "35fdbaedd5f7cefc35eb143f762dea82dec92188bc428c3cccb3d646299c8d7d",
}


def pinned_v112_root() -> Path:
    configured = os.environ.get(ENV_112)
    if not configured:
        if os.environ.get(REQUIRE_112) == "1":
            pytest.fail("required v1.1.2 pinned source missing")
        pytest.skip("v1.1.2 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_112
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        actual = hashlib.sha256((root / relative_path).read_bytes()).hexdigest()
        assert actual == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    assert FAMILY_112 in FAMILIES and FAMILY_112 in LAUNCH_SOURCES
    names = set(FAMILIES[FAMILY_112]) | set(LAUNCH_SOURCES[FAMILY_112])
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
    (destination / "VERSION").write_text("v1.1.2\n", encoding="utf-8")


def test_v112_detection_admission_and_verified_launcher_bind_official_source():
    root = pinned_v112_root()
    detection = detect_hermes(root)
    assert "1.1.2" in detection.version
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    base = (root / "gateway/platforms/base.py").read_text(encoding="utf-8")
    assert _detect_admission_completion(root, base) == (
        True,
        "verified-source-cohort",
    )
    ingress_digest = hashlib.sha256(
        (root / "gateway/session_ingress.py").read_bytes()
    ).hexdigest()
    authority_digest = hashlib.sha256(
        (root / "gateway/session_authority.py").read_bytes()
    ).hexdigest()
    assert any(
        isinstance(cohort, dict)
        and cohort.get("gateway.session_ingress") == ingress_digest
        and cohort.get("gateway.session_authority") == authority_digest
        for cohort in admission_completion.SOURCE_COHORTS
    )

    assert FAMILY_112 in FAMILIES and FAMILY_112 in LAUNCH_SOURCES
    assert "hermes_cli/main.py" in LAUNCH_SOURCES[FAMILY_112]
    from hermes_feishu_card.install import _writer_112

    assert _writer_112.COMMIT == COMMIT_112
    assert _writer_112.FAMILY_SOURCES == FAMILIES[FAMILY_112]
    assert _writer_112.LAUNCH_SOURCES == LAUNCH_SOURCES[FAMILY_112]
    verify_family(root, FAMILY_112)
    assert verify_launch_sources(root) == FAMILY_112
    assert verify_launch_sources(root, family=FAMILY_112) == FAMILY_112
    plugin._verify_official_enable_source(root, family=FAMILY_112)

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


def test_v112_registered_writer_and_launch_sources_reject_drift(tmp_path):
    source = pinned_v112_root()
    writer = tmp_path / "writer"
    _copy_family_sources(source, writer)
    assert verify_family(writer, FAMILY_112) is None
    assert verify_launch_sources(writer) == FAMILY_112

    target = writer / "hermes_cli/main.py"
    initial = target.read_bytes()
    target.write_bytes(initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer, family=FAMILY_112)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == "hermes_cli/main.py"
    finally:
        target.write_bytes(initial)
    assert verify_launch_sources(writer) == FAMILY_112

    family_target = writer / sorted(FAMILIES[FAMILY_112])[0]
    family_initial = family_target.read_bytes()
    family_target.write_bytes(family_initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused):
            verify_family(writer, FAMILY_112)
    finally:
        family_target.write_bytes(family_initial)
    assert verify_family(writer, FAMILY_112) is None


def test_v112_rendered_sources_stay_full_and_reject_drift(tmp_path):
    source = pinned_v112_root()
    assert detect_hermes(source).compatibility == "full"

    root = tmp_path / "rendered"
    _copy_rendered_sources(source, root)
    detection = detect_hermes(root)
    assert detection.version == "v1.1.2"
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


def test_v112_official_enable_routes_verified_source_and_rejects_drift(
    tmp_path, monkeypatch
):
    source = pinned_v112_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root) == FAMILY_112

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
    assert argv[-4:] == [
        "plugins",
        "enable",
        plugin.PLUGIN_KEY,
        "--no-allow-tool-override",
    ]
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


def test_v112_pm_dependency_revalidates_backend_proof(tmp_path, monkeypatch):
    from hermes_feishu_card.install import config_backend_0226, plugin_config_bytes

    root = pinned_v112_root()
    assert FAMILY_112 in FAMILIES
    sources = FAMILIES[FAMILY_112]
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
    assert pm_dependency._verify_observer_writer_before_admission(root) == FAMILY_112
    assert pm_dependency._verify_observer_writer_before_admission(
        root, family=FAMILY_112
    ) == FAMILY_112
    assert calls == [FAMILIES[FAMILY_112], FAMILIES[FAMILY_112]]
