"""Pinned Hermes v1.0.1 detection, admission, writer and launcher provenance."""
from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from hermes_feishu_card import admission_topology_0226 as topology
from hermes_feishu_card.install import base_contracts, patcher, plugin
from hermes_feishu_card.install._writer_0101 import (
    COMMIT as WRITER_COMMIT_0101,
    FAMILY_SOURCES as FAMILY_0101,
    LAUNCH_SOURCES as LAUNCH_0101,
)
from hermes_feishu_card.install.detect import _select_hook_strategy, detect_hermes
from hermes_feishu_card.install.plugin_config_bytes import (
    BOOT_GATE_FAMILIES,
    ConfigBytesRefused,
    FAMILIES,
    LAUNCH_SOURCES,
    verify_family,
    verify_launch_sources,
)


COMMIT_0101 = "1432f26bd6df5474ce36fb3c77acf4555de283c7"
FAMILY_NAME = "pm-0101"
FILE_HASHES = {
    "gateway/platforms/base.py": "a71c6219891569b6dd9988b07f13f312027ba439d0471703636082e0b25a6abd",
    "gateway/run_turn.py": "76e55ee8689a61278171a609275130e0b10866fae8237be648bb36c221a93695",
    "gateway/session_ingress.py": "1ef49e28cb5a215ae3144148e4d15faf32d3cf1aed41a79e4407f1b6bd906ab4",
    "gateway/session_authority.py": "4c61c4bdd433fe7f500399552cb10c8ab896188a407e869d4e1be6d2332e57db",
    "gateway/session_automation.py": "a07ff3f3ef9e725d1f3a0beebf559302cf5145e872805d46e7858fee1713e16a",
    "hermes_cli/main.py": "a7b6eee3850b6abec5e9f7360db74bec8762ff0ab61252237343d2c85c66fd02",
}


def pinned_v0101_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_0101_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_0101_PIN") == "1":
            pytest.fail("required v1.0.1 pinned source missing")
        pytest.skip("v1.0.1 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == COMMIT_0101
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    for relative_path, expected in FILE_HASHES.items():
        assert hashlib.sha256((root / relative_path).read_bytes()).hexdigest() == expected, relative_path
    return root


def _copy_family_sources(source: Path, destination: Path) -> None:
    for name in sorted(set(FAMILIES[FAMILY_NAME]) | set(LAUNCH_SOURCES[FAMILY_NAME])):
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def test_pm0101_writer_and_version_strategy_contracts():
    assert WRITER_COMMIT_0101 == COMMIT_0101
    assert FAMILIES[FAMILY_NAME] == FAMILY_0101
    assert LAUNCH_SOURCES[FAMILY_NAME] == LAUNCH_0101
    assert FAMILIES[FAMILY_NAME] is not FAMILY_0101
    assert FAMILY_NAME in BOOT_GATE_FAMILIES
    assert len(FAMILY_0101) == 129
    assert len(LAUNCH_0101) == 15
    assert all(len(d) == 64 for d in {**FAMILY_0101, **LAUNCH_0101}.values())

    assert _select_hook_strategy("v1.0.1") == "gateway_run_013_plus"
    assert _select_hook_strategy("v1.0.0") == "gateway_run_013_plus"
    assert _select_hook_strategy("v0.23.6") == "gateway_run_013_plus"
    assert _select_hook_strategy("v2026.4.23") == "legacy_gateway_run"
    assert _select_hook_strategy("v2026.5.0") == "gateway_run_013_plus"


def test_split_base_and_approval_transport_contracts_fail_closed():
    # Split base wrapper rejects drifted wrapper statements and extra args.
    drifted_wrapper = ast.parse(
        "class BasePlatformAdapter:\n"
        "    async def _process_message_background(self, event, session_key):\n"
        "        from gateway.profile_scope_prefetch import prefetched_delivery_scopes\n"
        "        async with prefetched_delivery_scopes(self, event):\n"
        "            await self._process_message_in_task(event, session_key)\n"
        "            return None\n"
        "    async def _process_message_in_task(self, event, session_key):\n"
        "        pass\n"
    )
    # Non-matching wrapper falls back to _process_message_background rather than
    # unwrapping an unverified split.
    assert base_contracts._find_exact_base_process_method(drifted_wrapper).name == "_process_message_background"

    bad_signature = ast.parse(
        "class BasePlatformAdapter:\n"
        "    async def _process_message_background(self, event, session_key):\n"
        "        from gateway.profile_scope_prefetch import prefetched_delivery_scopes\n"
        "        async with prefetched_delivery_scopes(self, event):\n"
        "            await self._process_message_in_task(event, session_key)\n"
        "    async def _process_message_in_task(self, event, session_key, extra=None):\n"
        "        pass\n"
    )
    with pytest.raises(ValueError, match="BasePlatformAdapter contract"):
        base_contracts._find_exact_base_process_method(bad_signature)

    # Approval transport accepts both verified shapes and rejects any drift.
    runner_tree = ast.parse(
        "class TurnRunner:\n"
        "    def _register(self):\n"
        "        from gateway.run_turn_runner_approval_transport import approval_transport\n"
        "        register(approval_transport(self))\n"
    )
    runner_cls = runner_tree.body[0]
    call_node = runner_cls.body[0].body[1].value
    target = "gateway/run_turn_runner_approval_transport.py"
    assert patcher._approval_transport_is_verified(
        runner_cls, call_node, {target: patcher._VERIFIED_APPROVAL_TRANSPORT}
    )
    assert patcher._approval_transport_is_verified(
        runner_cls, call_node, {target: patcher._VERIFIED_APPROVAL_TRANSPORT_0100}
    )
    assert not patcher._approval_transport_is_verified(
        runner_cls,
        call_node,
        {target: patcher._VERIFIED_APPROVAL_TRANSPORT_0100 + "\nx = 1\n"},
    )


def test_v0101_detection_and_verified_launcher_bind_official_source(tmp_path):
    root = pinned_v0101_root()
    detection = detect_hermes(root)
    assert detection.version == "v1.0.1"
    assert detection.supported is True
    assert detection.compatibility == "full", detection.reason
    assert detection.reason == "supported"
    assert detection.hook_strategy == "gateway_run_013_plus"
    assert detection.base_hook_strategy == "exact_base_delivery"
    assert detection.capabilities["admission_completion"] is True
    assert detection.capabilities["exact_base_delivery"] is True

    verify_family(root, FAMILY_NAME)
    assert verify_launch_sources(root) == FAMILY_NAME
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-0236")
    with pytest.raises(ConfigBytesRefused):
        verify_family(root, "pm-unknown")

    writer = tmp_path / "writer"
    _copy_family_sources(root, writer)
    target = writer / "hermes_cli/main.py"
    initial = target.read_bytes()
    target.write_bytes(initial + b"\n# unowned change\n")
    try:
        with pytest.raises(ConfigBytesRefused) as caught:
            verify_launch_sources(writer)
        assert caught.value.code == "launch-source-drift"
        assert caught.value.source == "hermes_cli/main.py"
    finally:
        target.write_bytes(initial)
    assert verify_launch_sources(writer) == FAMILY_NAME


def test_v0101_official_enable_rejects_launcher_drift(tmp_path, monkeypatch):
    source = pinned_v0101_root()
    root = tmp_path / "checkout"
    _copy_family_sources(source, root)
    assert verify_launch_sources(root) == FAMILY_NAME

    home = tmp_path / ".hermes"
    home.mkdir()
    config = home / "config.yaml"
    before = b"_config_version: 57\nplugins: {}\n"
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
    target = root / "hermes_cli/main.py"
    original = target.read_bytes()
    target.write_bytes(b"# unowned replacement\n")
    try:
        with pytest.raises(plugin.PluginConfigRefused) as caught:
            plugin._run_official_enable(binding)
        assert "launch-source-drift:hermes_cli/main.py" in str(caught.value)
        assert config.read_bytes() == before
    finally:
        target.write_bytes(original)


def test_v0101_per_file_closure_drift_is_rejected(tmp_path):
    source = pinned_v0101_root()
    copy = tmp_path / "closure"
    for mod in topology.SOURCE_HASHES_0102:
        rel = mod.replace(".", "/") + ".py"
        dst = copy / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / rel, dst)
    assert topology.source_bytes_0102(copy) is not None

    for mod in sorted(topology.SOURCE_HASHES_0102):
        rel = mod.replace(".", "/") + ".py"
        target = copy / rel
        original = target.read_bytes()
        target.write_bytes(original + b"\n# drift\n")
        try:
            assert topology.source_bytes_0102(copy) is None, rel
        finally:
            target.write_bytes(original)
    assert topology.source_bytes_0102(copy) is not None
