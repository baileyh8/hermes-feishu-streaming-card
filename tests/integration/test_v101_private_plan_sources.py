"""Real private writer plan against the pinned Hermes v1.0.1 checkout."""
from __future__ import annotations

import ast
import asyncio
import contextlib
import hashlib
import importlib.util
import os
import shutil
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace

import pytest

from hermes_feishu_card import admission_topology_0226 as topology
from hermes_feishu_card.install import decomposed_ownership, plugin, plugin_config_bytes
from hermes_feishu_card.install.detect import detect_hermes
from hermes_feishu_card.install.source_layout import (
    DECOMPOSED_PEER_SOURCES,
    DECOMPOSED_SOURCE_TARGETS,
    read_peer_contract_sources,
)


COMMIT_101 = "1432f26bd6df5474ce36fb3c77acf4555de283c7"


def _pinned_v101_root() -> Path:
    configured = os.environ.get("HFC_UPSTREAM_101_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_101_PIN") == "1":
            pytest.fail("required v1.0.1 pinned source missing")
        pytest.skip("v1.0.1 pinned source not supplied")
    root = Path(configured)
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10
    ).strip()
    assert head == COMMIT_101, (head, COMMIT_101)
    return root


def test_v101_private_plan_binds_every_writer_source(tmp_path):
    root = _pinned_v101_root()
    home = tmp_path / "home"
    home.mkdir()
    before = b"_config_version: 57\nplugins: {}\n"
    (home / "config.yaml").write_bytes(before)
    desired, enabled_before = plugin._expected_enabled_config(
        plugin._load_config_mapping(before)
    )
    plan = plugin_config_bytes._plan_enabled_bytes(
        root=root,
        python=Path(sys.executable),
        home=home,
        state_dir=tmp_path,
        before=before,
        desired=desired,
        enabled_before=enabled_before,
        historical_migration=False,
    )
    assert plan.family == "pm-101"
    assert plan.matches_expected(desired)
    assert b"hermes-feishu-card" in plan.postimage
    assert (home / "config.yaml").read_bytes() == before


def test_v101_pm101_observer_rebind(tmp_path, monkeypatch):
    from hermes_feishu_card.install import (
        legacy_observer,
        legacy_rebind,
        pm_dependency,
        runtime_python,
    )

    source = _pinned_v101_root()
    family = "pm-101"
    root = tmp_path / "checkout"
    names = set(plugin_config_bytes.FAMILIES[family]) | set(
        plugin_config_bytes.LAUNCH_SOURCES[family]
    )
    for relative in sorted(names):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
    home = tmp_path / "home"
    member = home / "plugins" / pm_dependency.NAME
    member.mkdir(parents=True)
    python = Path(sys.executable)
    binding = SimpleNamespace(
        checkout_root=root, hermes_home=home, runtime_python=python
    )
    monkeypatch.setattr(pm_dependency, "_owned", lambda _member: {"version": "5.0.36"})
    registration = pm_dependency.Registration(
        root, python, home, member, None, True, source_family=family
    )
    registration.post_python = python
    monkeypatch.setattr(plugin, "resolve_runtime_binding", lambda **_kwargs: binding)
    monkeypatch.setattr(
        runtime_python,
        "pm_managed_runtime_python",
        lambda *_args, **_kwargs: python,
    )
    monkeypatch.setattr(legacy_rebind, "_verify_runtime", lambda _: None)

    assert legacy_observer._pm_post_enable_binding(binding, registration) is binding
    registration.source_family = "pm-999"
    with pytest.raises(ValueError, match="does not match"):
        legacy_observer._pm_post_enable_binding(binding, registration)


def test_v101_profile_env_names_binding_rejects_hints_drift(tmp_path):
    source = _pinned_v101_root()
    family = "pm-101"
    sources = plugin_config_bytes.FAMILIES[family]
    package_init = "hermes_cli/left_core_migration/__init__.py"
    hints = "hermes_cli/left_core_migration/hints.py"
    phantom = "hermes_cli/left_core_migration/profile_env_names.py"

    assert package_init in sources
    assert hints in sources
    assert phantom not in sources
    assert not (source / phantom).exists()

    init_tree = ast.parse((source / package_init).read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.level == 0
        and node.module == "hermes_cli.left_core_migration.hints"
        and any(
            alias.name == "profile_env_names" and alias.asname is None
            for alias in node.names
        )
        for node in init_tree.body
    )
    hints_tree = ast.parse((source / hints).read_text(encoding="utf-8"))
    assert sum(
        isinstance(node, ast.FunctionDef) and node.name == "profile_env_names"
        for node in hints_tree.body
    ) == 1

    root = tmp_path / "writer"
    for relative in sorted(sources):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
    plugin_config_bytes.verify_family(root, family)

    target = root / hints
    original = target.read_bytes()
    needle = b"def profile_env_names() -> frozenset[str]:"
    assert original.count(needle) == 1
    target.write_bytes(
        original.replace(needle, b"def profile_env_names_drifted() -> frozenset[str]:")
    )
    try:
        with pytest.raises(plugin_config_bytes.ConfigBytesRefused):
            plugin_config_bytes.verify_family(root, family)
    finally:
        target.write_bytes(original)
    plugin_config_bytes.verify_family(root, family)


def test_v101_boot_children_disable_unverified_default_plugin_installs(
    tmp_path, monkeypatch
):
    """The v1.0.1 boot path must not run lazy default-plugin installs in shadow."""
    root = _pinned_v101_root()
    home = tmp_path / "home"
    home.mkdir()
    before = b"_config_version: 57\nplugins: {}\n"
    (home / "config.yaml").write_bytes(before)
    desired, enabled_before = plugin._expected_enabled_config(
        plugin._load_config_mapping(before)
    )

    environment = plugin_config_bytes.isolated_child_env(
        home, install_root=root, include_path=True
    )
    assert environment["HERMES_INSTALL_ROOT"] == str(root)
    assert environment["HERMES_DISABLE_LAZY_INSTALLS"] == "1"

    monkeypatch.setattr(
        plugin_config_bytes, "verify_0226_admission", lambda *_args, **_kwargs: None
    )
    captured = {}

    def refuse_child(argv, **kwargs):
        captured.update(kwargs["env"])
        return subprocess.CompletedProcess(argv, 73, stderr=b"")

    monkeypatch.setattr(plugin_config_bytes.subprocess, "run", refuse_child)
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused):
        plugin_config_bytes._plan_enabled_bytes(
            root=root,
            python=Path(sys.executable),
            home=home,
            state_dir=tmp_path,
            before=before,
            desired=desired,
            enabled_before=enabled_before,
            historical_migration=False,
        )
    assert captured["HERMES_INSTALL_ROOT"] == str(root)
    assert captured["HERMES_DISABLE_LAZY_INSTALLS"] == "1"
    assert (home / "config.yaml").read_bytes() == before


def test_v101_admission_pin_rejects_delivery_scope_drift(tmp_path):
    """A drifted profile_scope_prefetch must fail the pinned admission gate."""
    from hermes_feishu_card import admission_topology_0226 as topology

    root = _pinned_v101_root()
    names = set(topology.SOURCE_HASHES_101)
    names.add("gateway.profile_scope_prefetch")
    for name in names:
        relative = name.replace(".", "/") + ".py"
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, target)

    assert topology.source_bytes_101(tmp_path) is not None
    assert "gateway.profile_scope_prefetch" in topology.SOURCE_HASHES_101

    drifted = tmp_path / "gateway/profile_scope_prefetch.py"
    original = drifted.read_bytes()
    drifted.write_bytes(original + b"\n# unowned delivery-scope change\n")
    try:
        assert topology.source_bytes_101(tmp_path) is None
    finally:
        drifted.write_bytes(original)
    assert topology.source_bytes_101(tmp_path) is not None


def test_v101_rendered_adapter_stays_full_and_rejects_drift(tmp_path):
    """Render the pinned v1.0.1 sources and prove detection against those bytes."""
    source = _pinned_v101_root()
    root = tmp_path / "source"
    names = {
        *DECOMPOSED_SOURCE_TARGETS,
        *DECOMPOSED_PEER_SOURCES,
        *(name.replace(".", "/") + ".py" for name in topology.SOURCE_HASHES_101),
    }
    for name in sorted(names):
        path = source / name
        if path.is_file():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    (root / "VERSION").write_text("v1.0.1\n", encoding="utf-8")

    original = {name: (root / name).read_bytes() for name in DECOMPOSED_SOURCE_TARGETS}
    rendered = decomposed_ownership.render(
        original, peer_sources=read_peer_contract_sources(root)
    )
    assert {name: hashlib.sha256(raw).hexdigest() for name, raw in rendered.items()} == (
        topology.EXPECTED_RENDERED_HASHES_101
    )
    for name, raw in rendered.items():
        (root / name).write_bytes(raw)

    detection = detect_hermes(root)
    assert detection.version == "v1.0.1"
    assert detection.compatibility == "full", detection.reason
    assert detection.capabilities["admission_completion"] is True
    assert topology.source_bytes_101(root) is not None

    target = root / "gateway/run_turn_persistence.py"
    baseline = target.read_bytes()
    target.write_bytes(baseline + b"\n# unowned change\n")
    try:
        detection = detect_hermes(root)
        assert detection.compatibility == "partial"
        assert detection.capabilities["admission_completion"] is False
        assert topology.source_bytes_101(root) is None
    finally:
        target.write_bytes(baseline)
    assert detect_hermes(root).compatibility == "full"


def _v101_admission_modules(root: Path, monkeypatch):
    """Bind synthetic modules compiled from the exact pinned v1.0.1 closure."""
    from tests.integration.test_v0230_admission_sources import _build_modules

    pair = topology.source_bytes_101(root)
    assert pair is not None
    modules = _build_modules(
        root, pair[1], functions=topology.FUNCTIONS_101,
        decorated=topology.DECORATED_101, sync_decorated=topology.SYNC_DECORATED_101,
    )
    persistence = modules["gateway.session_persistence"].authority_persistence
    for name in (
        "session_ingress", "session_authority", "session_settlement_recovery",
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


def _load_real_v101_prefetch_module(root: Path, monkeypatch) -> ModuleType:
    """Execute the pinned prefetch module without importing the full Gateway."""
    for package_name in ("agent", "hermes_cli"):
        package = ModuleType(package_name)
        package.__path__ = []
        monkeypatch.setitem(sys.modules, package_name, package)
    prepared = ModuleType("agent.prepared_scopes")
    prepared.prepared_for = lambda _home: None
    prepared.remember_prepared = lambda *_args, **_kwargs: contextlib.nullcontext()
    prepared.scope_generation = lambda: 0
    monkeypatch.setitem(sys.modules, prepared.__name__, prepared)
    backend = ModuleType("hermes_cli.config_backend")
    backend.ConfigBackendUnavailable = type(
        "ConfigBackendUnavailable", (Exception,), {}
    )
    monkeypatch.setitem(sys.modules, backend.__name__, backend)
    module_name = "gateway.profile_scope_prefetch"
    spec = importlib.util.spec_from_file_location(
        module_name, root / "gateway/profile_scope_prefetch.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, module_name, module)
    spec.loader.exec_module(module)
    return module


def test_v101_admission_verifies_profile_scope_prefetch_closure(tmp_path, monkeypatch):
    """The runtime admission gate must accept the pinned v1.0.1 closure as loaded."""
    from hermes_feishu_card import admission_completion

    source = _pinned_v101_root()
    root = tmp_path / "source"
    for name in sorted(topology.SOURCE_HASHES_101):
        relative = name.replace(".", "/") + ".py"
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)

    modules = _v101_admission_modules(root, monkeypatch)
    verified = admission_completion._verified_with_mode()
    assert verified is not None and verified[2] is True
    assert verified[0] is modules["gateway.session_ingress"]
    assert verified[1] is modules["gateway.session_authority"]


def test_v101_shared_admission_closure_rejects_each_release_source_drift(
    tmp_path, monkeypatch
):
    """Both pinned releases carry the complete shared profile/transport evidence."""
    from hermes_feishu_card import admission_completion

    shared = {
        "gateway.profile_scope_prefetch",
        "gateway.run_turn_runner_approval_transport",
    }
    assert topology.SOURCE_HASHES_101 == topology.SOURCE_HASHES_102
    assert shared <= set(topology.SOURCE_HASHES_101)

    source = _pinned_v101_root()
    root = tmp_path / "source"
    for name in sorted(topology.SOURCE_HASHES_101):
        relative = name.replace(".", "/") + ".py"
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
    _v101_admission_modules(root, monkeypatch)
    assert topology.source_bytes_101(root) is not None
    assert topology.source_bytes_102(root) is not None
    assert admission_completion._verified_with_mode() is not None

    for name in sorted(shared):
        target = root / (name.replace(".", "/") + ".py")
        original = target.read_bytes()
        target.write_bytes(original + b"\n# unowned shared-source drift\n")
        try:
            assert topology.source_bytes_101(root) is None
            assert topology.source_bytes_102(root) is None
            assert admission_completion._verified_with_mode() is None
        finally:
            target.write_bytes(original)
    assert admission_completion._verified_with_mode() is not None


def test_v101_real_loaded_profile_scope_wrapper_is_bound_and_drift_refused(
    tmp_path, monkeypatch
):
    """The real @asynccontextmanager binding must be verified, not just its factory."""
    from hermes_feishu_card import admission_completion

    source = _pinned_v101_root()
    root = tmp_path / "source"
    for name in sorted(topology.SOURCE_HASHES_101):
        relative = name.replace(".", "/") + ".py"
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)

    modules = _v101_admission_modules(root, monkeypatch)
    prefetch = _load_real_v101_prefetch_module(root, monkeypatch)
    modules["gateway.profile_scope_prefetch"] = prefetch
    assert hasattr(prefetch.prefetched_profile_scopes, "__wrapped__")
    assert admission_completion._verified_with_mode() is not None

    original = prefetch.prefetched_profile_scopes
    monkeypatch.setattr(
        prefetch, "prefetched_profile_scopes", lambda *_args, **_kwargs: None
    )
    assert admission_completion._verified_with_mode() is None
    monkeypatch.setattr(prefetch, "prefetched_profile_scopes", original)
    assert admission_completion._verified_with_mode() is not None


def test_v101_admission_rejects_profile_scope_prefetch_drift(tmp_path, monkeypatch):
    """A same-file replacement of the pinned delivery-scope helper fails closed."""
    from hermes_feishu_card import admission_completion

    source = _pinned_v101_root()
    root = tmp_path / "source"
    for name in sorted(topology.SOURCE_HASHES_101):
        relative = name.replace(".", "/") + ".py"
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)

    modules = _v101_admission_modules(root, monkeypatch)
    assert admission_completion._verified_with_mode() is not None

    prefetch = modules["gateway.profile_scope_prefetch"]
    original = prefetch.prefetched_delivery_scopes
    monkeypatch.setattr(prefetch, "prefetched_delivery_scopes", lambda *_a, **_k: None)
    assert admission_completion._verified_with_mode() is None
    monkeypatch.setattr(prefetch, "prefetched_delivery_scopes", original)
    assert admission_completion._verified_with_mode() is not None

    drifted = root / "gateway/profile_scope_prefetch.py"
    baseline = drifted.read_bytes()
    drifted.write_bytes(baseline + b"\n# unowned delivery-scope change\n")
    try:
        assert topology.source_bytes_101(root) is None
        assert admission_completion._verified_with_mode() is None
    finally:
        drifted.write_bytes(baseline)
    assert admission_completion._verified_with_mode() is not None

def test_v101_drifted_prefetch_wrapper_fails_closed_without_source(monkeypatch):
    """Bytecode names alone cannot prove the exact v1.0.1 prefetch wrapper."""
    from types import ModuleType

    from hermes_feishu_card import hook_runtime

    namespace = {}
    exec(
        compile(
            """
async def _process_message_background(self, event, session_key):
    return (prefetched_delivery_scopes, self._process_message_in_task)

async def _process_message_in_task(self, event, session_key):
    return (
        capture_decomposed_base_context,
        finalize_exact_base_no_text,
        self._send_final_text,
    )

async def _send_final_text(self, *args, **kwargs):
    return (
        prepare_decomposed_base_final_delivery,
        self._record_delivery_obligation,
        self._send_with_retry,
        self._finalize_delivery_obligation,
    )
""",
            "<drifted-v101-wrapper>",
            "exec",
        ),
        namespace,
    )
    adapter = type(
        "BasePlatformAdapter",
        (),
        {
            name: namespace[name]
            for name in (
                "_process_message_background",
                "_process_message_in_task",
                "_send_final_text",
            )
        },
    )
    base_module = ModuleType("gateway.platforms.base")
    base_module.BasePlatformAdapter = adapter
    monkeypatch.setitem(sys.modules, base_module.__name__, base_module)

    assert not hook_runtime._is_exact_prefetched_process_wrapper(
        adapter._process_message_background
    )
    assert not hook_runtime._exact_base_delivery_hook_available()


def test_v101_rendered_hook_uses_verified_in_task_and_rejects_drift(monkeypatch):
    """The rendered v1.0.1 split process body must expose the exact hook."""
    from hermes_feishu_card import hook_runtime
    from hermes_feishu_card.install import patcher

    source = _pinned_v101_root()
    for package_name in ("gateway", "gateway.platforms"):
        package = ModuleType(package_name)
        package.__path__ = []
        monkeypatch.setitem(sys.modules, package_name, package)
    ledger_path = source / "gateway/platforms/base_delivery_ledger.py"
    spec = importlib.util.spec_from_file_location(
        "gateway.platforms.base_delivery_ledger", ledger_path
    )
    assert spec is not None and spec.loader is not None
    ledger_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ledger_module)
    monkeypatch.setitem(sys.modules, spec.name, ledger_module)

    patched = patcher.apply_base_patch(
        (source / "gateway/platforms/base.py").read_text(encoding="utf-8"),
        peer_sources=read_peer_contract_sources(source),
    )
    tree = ast.parse(patched)
    base_class, = [
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "BasePlatformAdapter"
    ]
    wanted = {
        "_process_message_background",
        "_process_message_in_task",
        "_send_final_text",
        "send_final_ledgered",
    }
    namespace = {
        "ledger_bracket": ledger_module.ledger_bracket,
        "logger": SimpleNamespace(info=lambda *_args, **_kwargs: None),
        "stop_reply_clock": lambda *_args, **_kwargs: None,
    }
    for node in base_class.body:
        if isinstance(node, ast.AsyncFunctionDef) and node.name in wanted:
            exec("from __future__ import annotations\n" + ast.unparse(node), namespace)
    assert wanted <= namespace.keys()
    live = type(
        "BasePlatformAdapter", (), {name: namespace[name] for name in wanted}
    )
    base_module = ModuleType("gateway.platforms.base")
    base_module.BasePlatformAdapter = live
    monkeypatch.setitem(sys.modules, base_module.__name__, base_module)

    assert hook_runtime._exact_base_delivery_hook_available()

    monkeypatch.delitem(namespace, "ledger_bracket")
    try:
        assert not hook_runtime._exact_base_delivery_hook_available()
    finally:
        monkeypatch.setitem(namespace, "ledger_bracket", ledger_module.ledger_bracket)
    assert hook_runtime._exact_base_delivery_hook_available()

    original_ledger = namespace["ledger_bracket"]
    namespace["ledger_bracket"] = object()
    try:
        assert not hook_runtime._exact_base_delivery_hook_available()
    finally:
        namespace["ledger_bracket"] = original_ledger
    assert hook_runtime._exact_base_delivery_hook_available()

    original = live._process_message_in_task

    async def empty(_self, _event, _session_key):
        return None

    live._process_message_in_task = empty
    try:
        assert not hook_runtime._exact_base_delivery_hook_available()
    finally:
        live._process_message_in_task = original
    assert hook_runtime._exact_base_delivery_hook_available()

    trace = []

    async def prepare(values):
        trace.append(("prepare", values["content"], values["obligation_id"]))
        return (
            values["delivery_adapter"],
            values["content"],
            values["reply_to"],
            values["metadata"],
        )

    monkeypatch.setattr(
        hook_runtime, "prepare_decomposed_base_final_delivery", prepare
    )
    sent = SimpleNamespace(success=True, message_id="confirmed")

    class Transport:
        name = "probe"
        calls = 0

        async def _send_with_retry(self, **kwargs):
            type(self).calls += 1
            trace.append(
                ("send", kwargs["content"], kwargs["reply_to"], kwargs["metadata"])
            )
            return sent

    transport = Transport()

    class Adapter:
        send_final_ledgered = namespace["send_final_ledgered"]

        def _final_delivery_adapter(self, _source):
            return transport

        async def _record_delivery_obligation(
            self, _event, _session_key, content, _adapter, _ephemeral
        ):
            trace.append(("record", content))
            return "obligation"

        async def _release_turn_marker(self, _event):
            trace.append(("release",))

        async def _finalize_delivery_obligation(
            self, obligation_id, _result, _event, _adapter
        ):
            trace.append(("finalize", obligation_id))

    event = SimpleNamespace(source=SimpleNamespace(chat_id="chat"))
    result = asyncio.run(
        Adapter().send_final_ledgered(
            event,
            "session",
            "answer",
            {"thread_id": "thread"},
            reply_to="anchor",
        )
    )
    assert result == (sent, transport)
    assert trace == [
        ("record", "answer"),
        ("release",),
        ("prepare", "answer", "obligation"),
        ("send", "answer", "anchor", {"thread_id": "thread"}),
        ("finalize", "obligation"),
    ]

    owners = []

    async def owned_once(values):
        trace.append(("hook", values["obligation_id"]))
        if owners:
            raise RuntimeError("hook already owns a different stage")
        owners.append(hook_runtime._ExactCardDeliveryAdapterProxy(values["delivery_adapter"]))
        return (
            owners[0], values["content"], values["reply_to"], values["metadata"]
        )

    monkeypatch.setattr(
        hook_runtime, "prepare_decomposed_base_final_delivery", owned_once
    )
    adapter = Adapter()
    trace.clear()
    Transport.calls = 0
    first, first_adapter = asyncio.run(
        adapter.send_final_ledgered(
            event, "session", "answer", {"thread_id": "thread"}, reply_to="anchor"
        )
    )
    assert first.success is True and Transport.calls == 0
    assert first_adapter is transport and len(owners) == 1
    assert owners[0]._delegate is transport
    assert not [item for item in trace if item[0] == "send"]

    trace.clear()
    second, second_adapter = asyncio.run(
        adapter.send_final_ledgered(
            event, "session", "answer", {"thread_id": "thread"}, reply_to="anchor"
        )
    )
    assert (second, second_adapter) == (sent, transport)
    assert Transport.calls == 1 and len(owners) == 1
    assert trace == [
        ("record", "answer"),
        ("release",),
        ("hook", "obligation"),
        ("send", "answer", "anchor", {"thread_id": "thread"}),
        ("finalize", "obligation"),
    ]

    namespace["logger"] = SimpleNamespace(
        info=lambda *_a, **_k: None,
        debug=lambda *_a, **_k: None,
        error=lambda *_a, **_k: None,
    )
    namespace.update(
        asyncio=asyncio,
        contextlib=contextlib,
        os=os,
        MessageEvent=object,
        ProcessingOutcome=SimpleNamespace(
            SUCCESS="success", FAILURE="failure", CANCELLED="cancelled"
        ),
        EphemeralReply=type("EphemeralReply", (), {}),
        _thread_metadata_for_event=lambda _event: {},
        _reply_anchor_for_event=lambda _event: "anchor",
        typing_metadata_for_turn=lambda *_args: {},
        _mark_notify_metadata=lambda metadata: dict(metadata),
        diagnostic_wake_muted=lambda _event: False,
    )

    @contextlib.asynccontextmanager
    async def prefetch(owner, candidate):
        trace.append(("scope", owner, candidate))
        yield

    prefetch_module = ModuleType("gateway.profile_scope_prefetch")
    prefetch_module.prefetched_delivery_scopes = prefetch
    monkeypatch.setitem(sys.modules, prefetch_module.__name__, prefetch_module)
    command_module = ModuleType("gateway.platforms.base_session_command")
    command_module.guard_under_commands = lambda _guard: None
    monkeypatch.setitem(sys.modules, command_module.__name__, command_module)

    sentinel = object()

    class ProcessAdapter(Adapter):
        _process_message_background = namespace["_process_message_background"]
        _process_message_in_task = namespace["_process_message_in_task"]
        _send_final_text = namespace["_send_final_text"]
        name = "probe"

        def __init__(self):
            self._active_sessions = {}
            self._pending_messages = {}
            self._expected_cancelled_tasks = set()
            self._streaming_tts_completed_turns = set()
            self.gateway_runner = None
            self._message_handler = self.handle

        async def handle(self, candidate):
            trace.append(("handler", candidate, sentinel))
            return sentinel

        async def _run_processing_hook(self, *_args):
            return None

        def _start_typing_refresh(self, *_args):
            return None

        async def _stop_typing_refresh(self, *_args, **_kwargs):
            return None

        def _media_delivery_scope(self, _source):
            return contextlib.nullcontext()

        def _unwrap_ephemeral(self, response):
            return response, None

        async def _extract_response_content(self, response, *_args, **_kwargs):
            trace.append(("extract", response))
            return SimpleNamespace(
                text_content="answer", images=[], media_files=[], local_files=[]
            )

        def _wants_auto_tts(self, *_args):
            return False

        def pause_typing_for_chat(self, *_args):
            return None

        async def _deliver_attachments(self, *_args, **_kwargs):
            return None

        async def _flush_text_debounce_now(self, *_args):
            return None

        async def _fire_post_delivery_callback(self, *_args):
            return None

        def _finish_session_task(self, *_args):
            return None

        def _streaming_tts_turn_key(self, *_args, **_kwargs):
            return None

    async def prepared(values):
        trace.append(("process-hook", values["obligation_id"]))
        return (
            values["delivery_adapter"],
            values["content"],
            values["reply_to"],
            values["metadata"],
        )

    monkeypatch.setattr(
        hook_runtime, "prepare_decomposed_base_final_delivery", prepared
    )
    process_adapter = ProcessAdapter()
    process_event = SimpleNamespace(source=SimpleNamespace(chat_id="chat"))
    trace.clear()
    asyncio.run(
        process_adapter._process_message_background(process_event, "process-session")
    )
    assert trace[0] == ("scope", process_adapter, process_event)
    assert ("handler", process_event, sentinel) in trace
    assert trace.index(("extract", sentinel)) < trace.index(
        ("process-hook", "obligation")
    )
    assert ("send", "answer", "anchor", {}) in trace
    assert sum(item[0] == "send" for item in trace) == 1
