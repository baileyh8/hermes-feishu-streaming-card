"""Supplementary v1.0.0 pm-100 pre-admission/backend-proof regressions."""
from __future__ import annotations

from pathlib import Path

import pytest

from hermes_feishu_card.install import legacy_observer
from hermes_feishu_card.install import plugin_config_bytes as planner
from hermes_feishu_card.install import pm_dependency
from hermes_feishu_card.install.detect import _select_hook_strategy


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("v2025.12.1", "legacy_gateway_run"),
        ("v2026.4.9", "legacy_gateway_run"),
        ("v2026.5.0", "gateway_run_013_plus"),
        ("v1.0.0", "gateway_run_013_plus"),
    ],
)
def test_v100_hook_strategy_preserves_calendar_boundary_and_major_one(version, expected):
    assert _select_hook_strategy(version) == expected


@pytest.mark.parametrize("explicit_family", [False, True])
def test_pm100_pre_admission_runs_backend_proof(tmp_path, monkeypatch, explicit_family):
    root = tmp_path / "hermes"
    root.mkdir()
    home = tmp_path / "home"
    home.mkdir(mode=0o700)
    (home / "config.yaml").write_bytes(b"_config_version: 57\nplugins: {}\n")

    monkeypatch.setattr(legacy_observer, "available", lambda _root: True)
    monkeypatch.setattr(
        planner, "verify_launch_sources", lambda _root, family=None: "pm-100"
    )
    seen = {}

    def capture(_root, _python, _home, *, before=None, sources=None):
        seen["sources"] = sources
        return object()

    monkeypatch.setattr(planner, "verify_0226_admission", capture)
    family = pm_dependency._verify_observer_writer_before_admission(
        root,
        family="pm-100" if explicit_family else None,
        python=Path("/usr/bin/python3"),
        home=home,
    )

    assert family == "pm-100"
    assert seen["sources"] == planner.FAMILIES["pm-100"]


def test_pm100_stale_config_schema_cannot_pass(tmp_path, monkeypatch):
    root = tmp_path / "hermes"
    root.mkdir()
    home = tmp_path / "home"
    home.mkdir(mode=0o700)
    version = {"value": 56}

    class _FakeIO:
        def read_file_state(self, _path, **_kwargs):
            stamp = str(version["value"]).encode()
            return None, b"_config_version: " + stamp + b"\nplugins: {}\n", None

    monkeypatch.setattr(
        "hermes_feishu_card.install.posix_transaction.read_file_state",
        _FakeIO().read_file_state,
    )
    monkeypatch.setattr(
        "hermes_feishu_card.install.config_backend_0226.verify_file_backend",
        lambda *_args, **_kwargs: object(),
    )

    with pytest.raises(planner.ConfigBytesRefused) as caught:
        planner.verify_0226_admission(
            root,
            Path("/usr/bin/python3"),
            home,
            sources=planner.FAMILIES["pm-100"],
        )
    assert caught.value.code == "upstream-migration-required"
    assert "Hermes v1.0.0 config migration must complete" in str(caught.value)

    version["value"] = 57
    planner.verify_0226_admission(
        root,
        Path("/usr/bin/python3"),
        home,
        sources=planner.FAMILIES["pm-100"],
    )


def test_pm100_launch_environment_disables_lazy_installs_at_spawn(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace

    from hermes_feishu_card.install import plugin

    root = _pinned_v100_root()
    home = tmp_path / "home"
    state = tmp_path / "state"
    home.mkdir()
    state.mkdir()
    before = b"_config_version: 57\nplugins: {}\n"
    config = home / "config.yaml"
    config.write_bytes(before)

    environments = []

    def plan_child(argv, **kwargs):
        environments.append(dict(kwargs["env"]))
        Path(argv[-1], "config.yaml").write_bytes(before)
        return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")

    monkeypatch.setattr(
        planner, "verify_0226_admission", lambda *_a, **_k: SimpleNamespace(verify=lambda: None)
    )
    monkeypatch.setattr(planner.subprocess, "run", plan_child)
    planner.plan_enabled_bytes(
        root=root,
        python=Path(sys.executable),
        home=home,
        state_dir=state,
        before=before,
        desired={},
        enabled_before=False,
    )
    assert len(environments) == 1
    assert environments[0]["HERMES_INSTALL_ROOT"] == str(root)
    assert environments[0]["HERMES_DISABLE_LAZY_INSTALLS"] == "1"

    enable_environments = []

    def enable_child(_argv, **kwargs):
        enable_environments.append(dict(kwargs["env"]))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(plugin.subprocess, "run", enable_child)
    binding = plugin.HermesRuntimeBinding(
        checkout_root=root,
        runtime_python=Path(sys.executable),
        runtime_python_resolved=Path(sys.executable).resolve(),
        python_identity="sha256:" + "0" * 64,
        hermes_home=home,
        config_path=config,
        purelib=home,
        platlib=home,
    )
    assert plugin._run_official_enable(binding) == 0
    assert len(enable_environments) == 1
    assert enable_environments[0]["HERMES_INSTALL_ROOT"] == str(root)
    assert enable_environments[0]["HERMES_DISABLE_LAZY_INSTALLS"] == "1"


def test_pm100_registration_is_handed_to_legacy_observer(tmp_path, monkeypatch):
    from argparse import Namespace
    from types import SimpleNamespace

    from hermes_feishu_card import cli
    from hermes_feishu_card.install import legacy_handoff, recovery

    detection = SimpleNamespace(root=tmp_path, decomposed=True, supported=True)
    registration = SimpleNamespace(adoption=None, source_family="pm-100")
    binding = SimpleNamespace(python_identity="new")
    calls = []

    monkeypatch.setattr(cli, "detect_hermes", lambda _root: detection)
    monkeypatch.setattr(cli, "_read_manifest", lambda _path: None)
    monkeypatch.setattr(legacy_handoff, "prepare", lambda *_a, **_k: None)
    monkeypatch.setattr(
        cli, "_ensure_hermes_runtime_package", lambda *_a, **_k: registration
    )
    monkeypatch.setattr(cli, "_ensure_hermes_feishu_sdk", lambda *_a, **_k: None)
    monkeypatch.setattr(cli, "_run_fixed_tag_v3_install", lambda *_a, **_k: None)
    monkeypatch.setattr(cli, "resolve_runtime_binding", lambda **_k: binding)
    monkeypatch.setattr(legacy_observer, "available", lambda _root: True)
    monkeypatch.setattr(
        legacy_observer,
        "prepare",
        lambda observed, **kwargs: calls.append((observed, kwargs)) or None,
    )
    monkeypatch.setattr(recovery, "install_decomposed", lambda *_a, **_k: True)
    args = Namespace(
        hermes_dir=str(tmp_path),
        hermes_home=None,
        profile_id=None,
        no_repair=False,
        accept_hermes_upgrade=False,
    )

    assert cli._run_install_core(args, []) == 0
    assert calls == [(binding, {"pm_registration": registration})]


def test_pm100_post_enable_observer_binding_is_accepted(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from hermes_feishu_card.install import legacy_rebind, runtime_python

    root = tmp_path / "root"
    home = tmp_path / "home"
    member = home / "plugins" / pm_dependency.NAME
    for directory in (root, home, member):
        directory.mkdir(parents=True, exist_ok=True)
    runtime = tmp_path / "python"
    binding = SimpleNamespace(
        checkout_root=root,
        hermes_home=home,
        runtime_python=runtime,
    )
    selected = SimpleNamespace(
        checkout_root=root,
        hermes_home=home,
        runtime_python=runtime,
        python_identity="sha256:" + "a" * 64,
    )
    registration = object.__new__(pm_dependency.Registration)
    registration.root = root
    registration.home = home
    registration.member = member
    registration.post_python = runtime
    registration.source_family = "pm-100"
    monkeypatch.setattr(registration, "_assert_current", lambda: None)
    monkeypatch.setattr(legacy_observer.plugin, "resolve_runtime_binding", lambda **_k: selected)
    monkeypatch.setattr(planner, "verify_launch_sources", lambda _root, family=None: family)
    monkeypatch.setattr(runtime_python, "pm_managed_runtime_python", lambda *_a, **_k: runtime)
    monkeypatch.setattr(legacy_rebind, "_verify_runtime", lambda _binding: None)

    assert legacy_observer._pm_post_enable_binding(binding, registration) is selected


def _pinned_source_root(version: str, env_name: str, require_name: str, commit: str) -> Path:
    import os
    import subprocess

    configured = os.environ.get(env_name)
    if not configured:
        if os.environ.get(require_name) == "1":
            pytest.fail(f"required {version} pinned source missing")
        pytest.skip(f"{version} pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    )
    assert head.strip() == commit
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], timeout=10
    )
    return root


def _pinned_v100_root() -> Path:
    return _pinned_source_root(
        "v1.0.0",
        "HFC_UPSTREAM_100_ROOT",
        "HFC_REQUIRE_100_PIN",
        "2e0157dd930767521e3f9ed1a7f61a7b59a0576d",
    )


def test_v100_patched_base_hook_is_available(monkeypatch):
    import asyncio
    import sys
    from logging import getLogger
    from types import FunctionType, ModuleType, SimpleNamespace

    from hermes_feishu_card import hook_runtime
    from hermes_feishu_card.admission_completion import _compiled_code
    from hermes_feishu_card.install.patcher import apply_base_patch
    from hermes_feishu_card.install.source_layout import read_peer_contract_sources

    root = _pinned_v100_root()
    base_path = root / "gateway/platforms/base.py"
    rendered = apply_base_patch(
        base_path.read_text(),
        peer_sources=read_peer_contract_sources(root),
    )
    assert "prepare_decomposed_base_final_delivery as" in rendered
    assert "prepare_exact_base_final_delivery as" not in rendered
    compiled = compile(
        rendered,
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
    base.logger = getLogger(__name__)
    base.stop_reply_clock = lambda *_args: None
    base._reply_anchor_for_event = lambda _event: "anchor"

    class BasePlatformAdapter:
        name = "test"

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
    BasePlatformAdapter.send_final_ledgered.__kwdefaults__ = {
        "is_ephemeral_response": False,
    }
    assert hook_runtime._exact_base_delivery_hook_available()

    trace = []
    direct_result = SimpleNamespace(success=True, message_id="direct")

    class Transport:
        name = "transport"

        async def _send_with_retry(self, **kwargs):
            trace.append(
                (
                    "send",
                    kwargs["content"],
                    kwargs["reply_to"],
                    kwargs["metadata"],
                )
            )
            return direct_result

    transport = Transport()

    class Adapter(BasePlatformAdapter):
        def _final_delivery_adapter(self, _source):
            return transport

        async def _record_delivery_obligation(
            self,
            _event,
            session_key,
            content,
            delivery_adapter,
            is_ephemeral_response,
        ):
            trace.append(
                (
                    "record",
                    session_key,
                    content,
                    delivery_adapter is transport,
                    is_ephemeral_response,
                )
            )
            return "obligation"

        async def _release_turn_marker(self, _event):
            trace.append(("release",))

        async def _finalize_delivery_obligation(
            self, obligation_id, result, _event, delivery_adapter
        ):
            trace.append(
                (
                    "finalize",
                    obligation_id,
                    result,
                    delivery_adapter is transport,
                )
            )

    async def refused_hook(values):
        trace.append(("hook-refused", values["obligation_id"], values["content"]))
        raise RuntimeError("synthetic hook failure")

    monkeypatch.setattr(
        hook_runtime, "prepare_decomposed_base_final_delivery", refused_hook
    )
    adapter = Adapter()
    event = SimpleNamespace(source=SimpleNamespace(chat_id="chat"))
    metadata = {"thread_id": "thread"}
    receipts = []

    def record_delivery(result):
        trace.append(("receipt", result))
        receipts.append(result)

    asyncio.run(
        adapter._send_final_text(
            event, "session", "answer", metadata, False, 0, record_delivery
        )
    )
    assert receipts == [direct_result]
    assert trace == [
        ("record", "session", "answer", True, False),
        ("release",),
        ("hook-refused", "obligation", "answer"),
        ("send", "answer", "anchor", metadata),
        ("finalize", "obligation", direct_result, True),
        ("receipt", direct_result),
    ]

    proxy = hook_runtime._ExactCardDeliveryAdapterProxy(transport)

    async def proxied_hook(values):
        trace.append(
            (
                "hook-proxy",
                values["obligation_id"],
                values["content"],
                values["reply_to"],
                values["metadata"],
            )
        )
        return proxy, values["content"], values["reply_to"], values["metadata"]

    monkeypatch.setattr(
        hook_runtime, "prepare_decomposed_base_final_delivery", proxied_hook
    )
    trace.clear()
    receipts.clear()
    asyncio.run(
        adapter._send_final_text(
            event, "session", "acked", metadata, False, 0, record_delivery
        )
    )
    assert len(receipts) == 1
    acked = receipts[0]
    assert acked is not direct_result
    assert acked.success is True
    assert acked.message_id is None
    assert trace == [
        ("record", "session", "acked", True, False),
        ("release",),
        ("hook-proxy", "obligation", "acked", "anchor", metadata),
        ("finalize", "obligation", acked, True),
        ("receipt", acked),
    ]


def test_v100_admission_rejects_progress_mixin_drift(tmp_path):
    """Admission must bind gateway/run_turn_progress.py clean and rendered bytes."""
    import shutil

    from hermes_feishu_card import admission_topology_0226 as topology
    from hermes_feishu_card.install import decomposed_ownership
    from hermes_feishu_card.install.source_layout import (
        DECOMPOSED_SOURCE_TARGETS,
        peer_contract_sources,
        read_peer_contract_bytes,
    )

    source = _pinned_v100_root()
    root = tmp_path / "hermes"
    relative_paths = {
        name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_100
    } | {"gateway/run_turn_progress.py"}
    for relative in relative_paths:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
    assert topology.source_bytes_100(root) is not None

    progress = root / "gateway/run_turn_progress.py"
    clean = progress.read_bytes()
    progress.write_bytes(clean + b"\n# unowned drift\n")
    assert topology.source_bytes_100(root) is None
    progress.write_bytes(clean)

    sources = {
        name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS
    }
    rendered = decomposed_ownership.render(
        sources,
        peer_sources=peer_contract_sources(read_peer_contract_bytes(source)),
    )
    assert "gateway/run_turn_progress.py" not in rendered
    for relative, raw in rendered.items():
        (root / relative).write_bytes(raw)
    pair = topology.source_bytes_100(root)
    assert pair is not None
    clean_peer = progress.read_bytes()
    progress.write_bytes(clean_peer + b"\n# unowned drift\n")
    assert topology.source_bytes_100(root) is None


def test_overload_stubs_resolve_to_the_unique_concrete_function():
    import ast
    import hashlib
    from types import CodeType

    from hermes_feishu_card import admission_topology_0226 as topology
    from hermes_feishu_card.admission_completion import (
        _compiled_code,
        _is_overload_stub,
    )

    source = b"""from typing import overload
@overload
def _record(row: object) -> object: ...
@overload
def _record(row: None) -> None: ...
def _record(row):
    return row
"""
    compiled = compile(source, "admissions.py", "exec")
    concrete = _compiled_code(compiled, "_record")
    assert concrete.co_firstlineno == 6
    assert topology._function_node(source, "_record") is not None
    ambiguous = source + b"def _record(row):\n    return row\n"
    assert topology._function_node(ambiguous, "_record") is None

    root = _pinned_v100_root()
    relative = "persistence/sqlite/authority/admissions.py"
    official = (root / relative).read_bytes()
    assert hashlib.sha256(official).hexdigest() == topology.SOURCE_HASHES_100[
        "persistence.sqlite.authority.admissions"
    ]
    nodes = [
        node for node in ast.parse(official).body
        if isinstance(node, ast.FunctionDef) and node.name == "_record"
    ]
    assert [bool(node.decorator_list) for node in nodes] == [True, True, True, False]
    compiled_official = compile(official, str(root / relative), "exec", dont_inherit=True)
    candidates = [
        code for code in compiled_official.co_consts
        if isinstance(code, CodeType) and code.co_name == "_record"
    ]
    assert len(candidates) == 4
    assert all(_is_overload_stub(code) for code in candidates[:3])
    assert not _is_overload_stub(candidates[3])
    assert _compiled_code(compiled_official, "_record").co_firstlineno == nodes[3].lineno


def _v100_admission_modules(root: Path, monkeypatch):
    """Bind synthetic modules compiled from the exact pinned v1.0.0 source."""
    import sys

    from hermes_feishu_card import admission_topology_0226 as topology
    from tests.integration.test_v0230_admission_sources import _build_modules

    pair = topology.source_bytes_100(root)
    assert pair is not None
    modules = _build_modules(
        root,
        pair[1],
        functions=topology.FUNCTIONS_100,
        decorated=topology.DECORATED_100,
        sync_decorated=topology.SYNC_DECORATED_100,
    )
    persistence = modules["gateway.session_persistence"].authority_persistence
    for name in (
        "session_ingress",
        "session_authority",
        "session_settlement_recovery",
        "session_automation",
    ):
        modules["gateway." + name].authority_persistence = persistence
    sqlite_prefix = "persistence.sqlite.authority."
    admissions, store, runtime, helpers, ends = (
        modules[sqlite_prefix + name]
        for name in ("admissions", "_admission_store", "runtime", "_runtime", "_runtime_ends")
    )
    admissions.store = store
    admissions.refused = runtime.refused = helpers.refused
    runtime._runtime_ends = ends
    vocabulary = modules["persistence.authority.vocabulary"].retry_input
    store.retry_input = helpers.retry_input = vocabulary
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    return modules


def test_v100_admission_verifies_pinned_runtime(monkeypatch):
    """The pinned v1.0.0 ingress/authority pair must pass the runtime gate."""
    from hermes_feishu_card import admission_completion

    root = _pinned_v100_root()
    modules = _v100_admission_modules(root, monkeypatch)
    verified = admission_completion._verified_with_mode()
    assert verified is not None and verified[2] is True
    assert verified[0] is modules["gateway.session_ingress"]
    assert verified[1] is modules["gateway.session_authority"]


def test_v100_admission_allows_lazily_unloaded_progress(monkeypatch):
    """The lazily imported progress mixin must not be required at ordinary admission."""
    import sys

    from hermes_feishu_card import admission_completion

    root = _pinned_v100_root()
    _v100_admission_modules(root, monkeypatch)
    monkeypatch.delitem(sys.modules, "gateway.run_turn_progress")

    verified = admission_completion._verified_with_mode()
    assert verified is not None and verified[2] is True


def test_v100_admission_runtime_order_advances(monkeypatch):
    """The verified v1.0.0 authority must expose the live admission row lookup."""
    from hermes_feishu_card import admission_completion

    root = _pinned_v100_root()
    modules = _v100_admission_modules(root, monkeypatch)
    assert admission_completion._verified_with_mode() is not None
    authority = modules["gateway.session_authority"]
    assert callable(getattr(authority, "admission_row", None))
    assert callable(getattr(authority, "authority_persistence", None))


def test_v100_admission_rejects_loaded_binding_drift(tmp_path, monkeypatch):
    """A same-file replacement of a loaded admission helper fails closed."""
    import shutil

    from hermes_feishu_card import admission_completion
    from hermes_feishu_card import admission_topology_0226 as topology

    source = _pinned_v100_root()
    root = tmp_path / "source"
    for name in sorted(topology.SOURCE_HASHES_100):
        relative = name.replace(".", "/") + ".py"
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)

    modules = _v100_admission_modules(root, monkeypatch)
    assert admission_completion._verified_with_mode() is not None

    ingress = modules["gateway.session_ingress"]
    original = ingress.execute_admission
    monkeypatch.setattr(ingress, "execute_admission", lambda *_a, **_k: None)
    assert admission_completion._verified_with_mode() is None
    monkeypatch.setattr(ingress, "execute_admission", original)
    assert admission_completion._verified_with_mode() is not None


@pytest.mark.parametrize(
    ("version", "env_name", "require_name", "commit"),
    [
        (
            "v1.0.0",
            "HFC_UPSTREAM_100_ROOT",
            "HFC_REQUIRE_100_PIN",
            "2e0157dd930767521e3f9ed1a7f61a7b59a0576d",
        ),
        (
            "v1.0.1",
            "HFC_UPSTREAM_101_ROOT",
            "HFC_REQUIRE_101_PIN",
            "1432f26bd6df5474ce36fb3c77acf4555de283c7",
        ),
        (
            "v1.0.2",
            "HFC_UPSTREAM_102_ROOT",
            "HFC_REQUIRE_102_PIN",
            "750c82d8c6ea29fe0d431cd71d4baef86692eb64",
        ),
        (
            "v1.0.3",
            "HFC_UPSTREAM_103_ROOT",
            "HFC_REQUIRE_103_PIN",
            "0d1146454c1f98757ec420f14ab480c29dc8367e",
        ),
        (
            "v1.0.4",
            "HFC_UPSTREAM_104_ROOT",
            "HFC_REQUIRE_104_PIN",
            "3158e0779add50282a6fa69e16e4eb2a26a9a623",
        ),
    ],
)
def test_v100_old_manifest_keeps_progress_as_read_only_peer(
    tmp_path, version, env_name, require_name, commit
):
    """Old manifests preserve installed ownership while the peer stays unowned."""
    import json
    from hashlib import sha256
    import shutil

    from hermes_feishu_card.install import decomposed_ownership
    from hermes_feishu_card.install import recovery
    from hermes_feishu_card.install.detect import detect_hermes
    from hermes_feishu_card.install.source_layout import (
        BACKUP_SUFFIX,
        DECOMPOSED_PEER_SOURCES,
        DECOMPOSED_SOURCE_TARGETS,
        MANIFEST_NAME,
        read_peer_contract_sources,
    )

    source = _pinned_source_root(version, env_name, require_name, commit)
    root = tmp_path / "hermes"
    for name in (*DECOMPOSED_SOURCE_TARGETS, *DECOMPOSED_PEER_SOURCES):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    (root / "VERSION").write_text(version + "\n")

    progress = "gateway/run_turn_progress.py"
    assert progress in DECOMPOSED_PEER_SOURCES
    assert progress not in DECOMPOSED_SOURCE_TARGETS
    originals = {
        name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS
    }
    rendered = decomposed_ownership.render(
        originals, peer_sources=read_peer_contract_sources(root)
    )
    assert progress not in rendered
    for name, raw in rendered.items():
        (root / name).write_bytes(raw)
    for name, raw in originals.items():
        (root / (name + BACKUP_SUFFIX)).write_bytes(raw)
    manifest = {
        "manifest_version": 4,
        "layout": "gateway-decomposed-v1",
        "integration_mode": "legacy-patch",
        "targets": {
            name: {
                "path": name,
                "backup": name + BACKUP_SUFFIX,
                "original_sha256": sha256(raw).hexdigest(),
                "patched_sha256": sha256(rendered[name]).hexdigest(),
            }
            for name, raw in originals.items()
        },
    }
    manifest["integrity"] = decomposed_ownership.snapshot_provenance(
        originals, rendered
    )
    (root / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n")
    peer_bytes = {
        name: (root / name).read_bytes() for name in DECOMPOSED_PEER_SOURCES
    }
    official_progress = (root / progress).read_bytes()
    assert progress not in manifest["targets"]
    assert set(manifest["targets"]) == set(DECOMPOSED_SOURCE_TARGETS)
    for name in DECOMPOSED_PEER_SOURCES:
        assert not (root / (name + BACKUP_SUFFIX)).exists()

    older = tmp_path / "older-cohort"
    shutil.copytree(root, older)
    (older / "VERSION").write_text("v0.23.6\n")
    cohort_source = "gateway/run_turn_hygiene.py"
    cohort_backup = older / (cohort_source + BACKUP_SUFFIX)
    cohort_backup.write_bytes(cohort_backup.read_bytes() + b"\n# earlier cohort\n")
    older_originals = {
        name: (older / (name + BACKUP_SUFFIX)).read_bytes()
        for name in DECOMPOSED_SOURCE_TARGETS
    }
    older_rendered = decomposed_ownership.render(
        older_originals, peer_sources=read_peer_contract_sources(older)
    )
    for name, raw in older_originals.items():
        (older / (name + BACKUP_SUFFIX)).write_bytes(raw)
    for name, raw in older_rendered.items():
        (older / name).write_bytes(raw)
    older_manifest = {
        "manifest_version": 4,
        "layout": "gateway-decomposed-v1",
        "integration_mode": "legacy-patch",
        "targets": {
            name: {
                "path": name,
                "backup": name + BACKUP_SUFFIX,
                "original_sha256": sha256(raw).hexdigest(),
                "patched_sha256": sha256(older_rendered[name]).hexdigest(),
            }
            for name, raw in older_originals.items()
        },
    }
    older_manifest["integrity"] = decomposed_ownership.snapshot_provenance(
        older_originals, older_rendered
    )
    (older / MANIFEST_NAME).write_text(json.dumps(older_manifest, indent=2) + "\n")
    older_manifest_bytes = (older / MANIFEST_NAME).read_bytes()
    older_rendered_bytes = {
        name: (older / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS
    }

    (older / progress).unlink()
    assert decomposed_ownership._inspect(older)[3] == "installed"
    assert (older / MANIFEST_NAME).read_bytes() == older_manifest_bytes
    assert not (older / (progress + BACKUP_SUFFIX)).exists()
    (older / progress).write_bytes(official_progress)
    assert decomposed_ownership._inspect(older)[3] == "installed"
    assert (older / MANIFEST_NAME).read_bytes() == older_manifest_bytes
    assert (older / progress).read_bytes() == official_progress
    assert not (older / (progress + BACKUP_SUFFIX)).exists()
    for name, raw in older_rendered_bytes.items():
        assert (older / name).read_bytes() == raw

    assert decomposed_ownership._inspect(root)[3] == "installed"
    manifest_bytes = (root / MANIFEST_NAME).read_bytes()
    assert (root / progress).read_bytes() == official_progress
    assert not (root / (progress + BACKUP_SUFFIX)).exists()
    detection = detect_hermes(root)
    assert detection.supported is True and detection.compatibility == "full"
    unapproved = recovery.plan_recovery(detection)
    assert unapproved.state == "installed" and not unapproved.executable
    approved = recovery.plan_recovery(detection, accept_hermes_upgrade=True)
    assert approved.state == "installed" and not approved.executable

    def check_peer_state(content):
        path = root / progress
        if content is None:
            path.unlink()
        else:
            path.write_bytes(content)
        assert decomposed_ownership._inspect(root)[3] == "installed"
        assert (root / MANIFEST_NAME).read_bytes() == manifest_bytes
        assert not (root / (progress + BACKUP_SUFFIX)).exists()
        peer_detection = detect_hermes(root)
        if version == "v1.0.0":
            assert peer_detection.supported is False
            assert "gateway/run_turn_progress.py" in peer_detection.reason
        else:
            assert peer_detection.supported is True
            assert peer_detection.compatibility == "full"
            assert recovery.install_decomposed(peer_detection) is False
            assert (root / MANIFEST_NAME).read_bytes() == manifest_bytes
            assert not (root / (progress + BACKUP_SUFFIX)).exists()
        if content is None:
            assert not path.exists()
        else:
            assert path.read_bytes() == content

    check_peer_state(None)
    check_peer_state(official_progress + b"\n# unowned drift\n")
    check_peer_state(b"# HERMES_FEISHU_CARD_untrusted\n")
    (root / progress).write_bytes(official_progress)

    if version == "v1.0.0":
        extension = "gateway/run_background.py"
        extension_root = tmp_path / "legitimate-extension"
        shutil.copytree(root, extension_root)
        extension_manifest = json.loads((extension_root / MANIFEST_NAME).read_text())
        extension_manifest["targets"].pop(extension)
        (extension_root / MANIFEST_NAME).write_text(
            json.dumps(extension_manifest, indent=2) + "\n"
        )
        (extension_root / (extension + BACKUP_SUFFIX)).unlink()
        (extension_root / extension).write_bytes((source / extension).read_bytes())
        assert decomposed_ownership._inspect(extension_root)[3] == "stale_unpatched"
        extension_detection = detect_hermes(extension_root)
        assert extension_detection.supported is True
        assert extension_detection.compatibility == "full"
        extension_plan = recovery.plan_recovery(
            extension_detection, accept_hermes_upgrade=True
        )
        assert extension_plan.executable is True
        recovery.execute_recovery(
            extension_detection,
            expected_fingerprint=extension_plan.fingerprint,
            accept_hermes_upgrade=True,
        )
        extension_installed = json.loads((extension_root / MANIFEST_NAME).read_text())
        assert extension in extension_installed["targets"]
        assert progress not in extension_installed["targets"]
        assert (extension_root / (extension + BACKUP_SUFFIX)).read_bytes() == (
            source / extension
        ).read_bytes()
        assert (extension_root / progress).read_bytes() == official_progress
        assert not (extension_root / (progress + BACKUP_SUFFIX)).exists()

    detection = detect_hermes(root)
    assert detection.supported is True and detection.compatibility == "full"
    assert recovery.install_decomposed(detection) is False
    assert (root / MANIFEST_NAME).read_bytes() == manifest_bytes
    assert (root / progress).read_bytes() == official_progress
    assert not (root / (progress + BACKUP_SUFFIX)).exists()
    assert decomposed_ownership._inspect(root)[3] == "installed"

    recovery.restore_decomposed(detect_hermes(root))
    assert decomposed_ownership._inspect(root)[3] == "clean"
    assert not (root / MANIFEST_NAME).exists()
    for name in DECOMPOSED_SOURCE_TARGETS:
        assert (root / name).read_bytes() == (source / name).read_bytes(), name
        assert not (root / (name + BACKUP_SUFFIX)).exists()
    for name, raw in peer_bytes.items():
        assert (root / name).read_bytes() == raw
        assert not (root / (name + BACKUP_SUFFIX)).exists()

    assert recovery.install_decomposed(detect_hermes(root)) is True
    reinstalled = json.loads((root / MANIFEST_NAME).read_text())
    assert set(reinstalled["targets"]) == set(DECOMPOSED_SOURCE_TARGETS)
    assert progress not in reinstalled["targets"]
    for name, raw in originals.items():
        assert (root / (name + BACKUP_SUFFIX)).read_bytes() == raw
    for name, raw in peer_bytes.items():
        assert (root / name).read_bytes() == raw
        assert not (root / (name + BACKUP_SUFFIX)).exists()
    assert decomposed_ownership._inspect(root)[3] == "installed"
