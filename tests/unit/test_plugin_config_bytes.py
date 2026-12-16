"""Byte ownership at the official-enable boundary; config semantics are not receipts."""

import json
import ast
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock
from types import SimpleNamespace

import pytest
import yaml

from hermes_feishu_card.install import plugin


@pytest.fixture
def shadow_acl(tmp_path):
    """Execute the actual adapter against a source-bound upstream-shaped helper."""
    from hermes_feishu_card.install import plugin_config_bytes as planner

    source = (
        "def _grant(path, is_dir=True, expected=None, subtree_has_link=None):\n"
        "    raise AssertionError('native ACL implementation must not execute')\n"
    )
    path = tmp_path / "hermes_dir_acl.py"
    path.write_bytes(source.encode())
    acl = SimpleNamespace(__name__="hermes_dir_acl", __file__=str(path))
    namespace = {"__name__": "hermes_dir_acl"}
    exec(compile(source, str(path), "exec"), namespace)
    acl._grant = namespace["_grant"]

    class Refused(Exception):
        pass

    def deny(reason, stage, member):
        assert (reason, stage, member) == (
            "acl-helper-drift", "plan", "hermes_dir_acl.py"
        )
        raise Refused(reason)

    names = {"_refuse_shadow_acl_grant", "_restrict_shadow_acl"}
    tree = ast.parse(planner._CHILD)
    functions = ast.Module(
        body=[node for node in tree.body if isinstance(node, ast.FunctionDef)
              and node.name in names], type_ignores=[],
    )
    scope = {
        "root": tmp_path, "Path": Path, "hashlib": hashlib, "deny": deny,
        "request": {"sources": {"hermes_dir_acl.py": hashlib.sha256(path.read_bytes()).hexdigest()}},
    }
    exec(compile(functions, "<private-planner-adapter>", "exec"), scope)
    return acl, scope["_restrict_shadow_acl"], Refused, path


def test_shadow_acl_fails_without_entering_native_implementation(shadow_acl):
    acl, restrict, _, _ = shadow_acl
    restrict(acl)
    for kwargs in ({}, {"is_dir": False, "expected": "bound", "subtree_has_link": True}):
        with pytest.raises(PermissionError, match="^ACL changes are outside private config planning$"):
            acl._grant("private-home", **kwargs)


@pytest.mark.parametrize("drift", ["source", "origin", "module", "replacement", "code", "defaults", "bool-default", "kwdefaults"])
def test_shadow_acl_refuses_source_or_callable_drift(shadow_acl, drift):
    acl, restrict, refused, path = shadow_acl
    original = acl._grant
    if drift == "source":
        path.write_bytes(path.read_bytes() + b"# changed\n")
    elif drift == "origin":
        acl.__file__ = str(path.parent / "other.py")
    elif drift == "module":
        acl.__name__ = "unverified"
    elif drift == "replacement":
        acl._grant = Mock()
    elif drift == "code":
        original.__code__ = (lambda *args, **kwargs: True).__code__
    elif drift == "defaults":
        original.__defaults__ = (False, None, None)
    elif drift == "bool-default":
        original.__defaults__ = (1, None, None)
    else:
        original.__kwdefaults__ = {"extra": None}
    before = acl._grant
    with pytest.raises(refused):
        restrict(acl)
    assert acl._grant is before


@pytest.mark.parametrize("family", ["pm-0225", "pm-0226", "pm-0227", "pm-0230", "pm-0231", "pm-0232", "pm-0233", "pm-0234", "pm-0235", "pm-0236", "pm-100", "pm-103", "pm-104", "pm-101", "pm-102"])
@pytest.mark.parametrize("name", ["_grant_with_pywin32", "_grant_with_icacls", "_whoami_sid"])
def test_shadow_acl_profile_guard_cannot_be_caught_or_disable_itself(tmp_path, name, family):
    from hermes_feishu_card.install import plugin_config_bytes as planner

    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "request.json").write_text(json.dumps({
        "real_home": str(tmp_path / "real"), "family": family,
        "sources": planner.FAMILIES[family],
    }))
    guard = planner._CHILD.split("for name,digest in request['sources'].items():", 1)[0]
    # Exercise the Windows branch on every host, in a fresh real child only.
    guard = guard.replace(
        "sys.platform=='win32' and request['family'] in ('pm-0225', 'pm-0226', 'pm-0227', 'pm-0230', 'pm-0231', 'pm-0232', 'pm-0233', 'pm-0234', 'pm-0235', 'pm-0236', 'pm-100', 'pm-103', 'pm-104', 'pm-101', 'pm-102')",
        "request['family'] in ('pm-0225', 'pm-0226', 'pm-0227', 'pm-0230', 'pm-0231', 'pm-0232', 'pm-0233', 'pm-0234', 'pm-0235', 'pm-0236', 'pm-100', 'pm-103', 'pm-104', 'pm-101', 'pm-102')",
    )
    probe = guard + (
        "\nscope={'__name__':'hermes_dir_acl','sentinel':home/'entered'}\n"
        f"exec(\"def {name}():\\n    sentinel.write_text('bad')\",scope)\n"
        "try:\n"
        f"    scope[{name!r}]()\n"
        "except BaseException:\n    pass\n"
        "(home/'continued').write_text('bad')\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe, str(tmp_path), str(shadow)],
        env=planner.isolated_child_env(shadow), capture_output=True, timeout=10,
    )
    assert result.returncode == 73
    assert not (shadow / "entered").exists()
    assert not (shadow / "continued").exists()
    marker = b"HFC_CONFIG_PLAN_DENY "
    line = next(line for line in result.stderr.splitlines() if line.startswith(marker))
    assert json.loads(line[len(marker):]) == {
        "reason": "acl-grant-attempt", "stage": "profile", "source": "hermes_dir_acl.py"
    }


@pytest.fixture
def planned(tmp_path, monkeypatch):
    root, home = tmp_path / "checkout", tmp_path / "home"
    root.mkdir()
    home.mkdir()
    original = b"# original\r\nplugins: {}\r\nother: keep\r\n"
    (home / "config.yaml").write_bytes(original)
    binding = plugin.HermesRuntimeBinding(
        root,
        Path(sys.executable),
        Path(sys.executable),
        "sha256:" + "a" * 64,
        home,
        home / "config.yaml",
        root,
        root,
    )
    preimage = plugin.prepare_plugin_config(binding)
    expected, _ = plugin._expected_enabled_config(yaml.safe_load(original))
    official = yaml.safe_dump(expected).encode()
    # This is a deterministic injected process port, not a production serializer.
    monkeypatch.setattr(
        plugin,
        "_plan_enabled_config_bytes",
        lambda *a: SimpleNamespace(
            postimage=official,
            verify_source=lambda: None,
            matches_expected=lambda expected: yaml.safe_load(official) == expected,
        ),
        raising=False,
    )
    return binding, preimage, original, official


@pytest.mark.parametrize("outcome", ["exception", "nonzero", "success", "journal"])
def test_same_mapping_concurrent_bytes_are_never_claimed(planned, monkeypatch, outcome):
    binding, preimage, _, official = planned
    changed = b"# concurrent user comment\r\n" + official.replace(b"\n", b"\r\n")
    assert yaml.safe_load(changed) == yaml.safe_load(official)

    def enable(candidate):
        candidate.config_path.write_bytes(official)
        candidate.config_path.write_bytes(changed)
        if outcome == "exception":
            raise OSError("official failed after concurrent comment edit")
        return 1 if outcome == "nonzero" else 0

    monkeypatch.setattr(plugin, "_run_official_enable", enable)
    journal = Mock(side_effect=OSError("journal failure"))
    if outcome == "journal":
        monkeypatch.setattr(plugin, "_rewrite_private_journal", journal)
    with pytest.raises(plugin.PluginConfigRefused):
        plugin.enable_plugin(binding, preimage)
    assert binding.config_path.read_bytes() == changed
    assert preimage.backup_path.is_file()
    if outcome == "journal":
        journal.assert_not_called()  # Reject before the bytes become ownership.


@pytest.mark.parametrize("later", ["journal", "restore"])
def test_byte_edit_after_verified_enable_refuses_later_restore(
    planned, monkeypatch, later
):
    binding, preimage, _, official = planned
    changed = b"# concurrent after write\n" + official

    def enable(candidate):
        candidate.config_path.write_bytes(official)
        return 0

    monkeypatch.setattr(plugin, "_run_official_enable", enable)
    if later == "journal":

        def fail_journal(*args, **kwargs):
            binding.config_path.write_bytes(changed)
            raise OSError("journal failed after concurrent edit")

        monkeypatch.setattr(plugin, "_rewrite_private_journal", fail_journal)
        with pytest.raises(plugin.PluginConfigRefused, match="changed"):
            plugin.enable_plugin(binding, preimage)
    else:
        ownership = plugin.enable_plugin(binding, preimage)
        binding.config_path.write_bytes(changed)
        with pytest.raises(plugin.PluginConfigRefused, match="changed"):
            plugin.restore_plugin_config(binding, preimage, ownership)
    assert binding.config_path.read_bytes() == changed
    assert preimage.backup_path.is_file()


def test_non_alias_disabled_entry_is_preserved():
    # Official entrypoint name/key/leaf are all hyphenated. An underscore name
    # is another user selection, not HFC's alias to remove.
    before = {"plugins": {"disabled": ["hermes_feishu_card", "keep"]}}
    expected, enabled = plugin._expected_enabled_config(before)
    assert not enabled
    assert expected["plugins"]["disabled"] == ["hermes_feishu_card", "keep"]


def test_config_plan_allows_only_the_writer_schema_stamp():
    from hermes_feishu_card.install.plugin_config_bytes import ConfigBytesPlan

    root = Path("/verified/writer")
    expected = {
        "plugins": {"enabled": ["hermes-feishu-card"], "disabled": []},
        "other": "keep",
    }
    plan = ConfigBytesPlan(
        b"plugins: {enabled: [hermes-feishu-card], disabled: []}\nother: keep\n_config_version: 51\n",
        root,
        "pm-0224",
        51,
    )
    assert plan.matches_expected(expected)
    assert plan.matches_expected({**expected, "_config_version": 50})
    assert plan.matches_expected({**expected, "_config_version": 51})
    assert not plan.matches_expected({**expected, "_config_version": 52})
    assert not plan.matches_expected({**expected, "_config_version": "51"})
    assert not plan.matches_expected({**expected, "other": "changed"})
    assert not plan.matches_expected({**expected, "plugins": {"enabled": [], "disabled": []}})


def test_config_plan_rejects_a_stamp_that_did_not_come_from_its_writer():
    from hermes_feishu_card.install.plugin_config_bytes import ConfigBytesPlan

    expected = {"plugins": {}, "other": "keep"}
    plan = ConfigBytesPlan(
        b"plugins: {}\nother: keep\n_config_version: 52\n",
        Path("/verified/writer"),
        "pm-0224",
        51,
    )
    assert not plan.matches_expected(expected)
    assert not plan.matches_expected({**expected, "_config_version": 52})


def test_unknown_writer_refuses_before_any_child(tmp_path, monkeypatch):
    from hermes_feishu_card.install import plugin_config_bytes as planner

    root, home, state = tmp_path / "root", tmp_path / "home", tmp_path / "state"
    for directory in (root, home, state):
        directory.mkdir()
    child = Mock(side_effect=AssertionError("unknown writer must not execute"))
    monkeypatch.setattr(planner.subprocess, "run", child)
    with pytest.raises(planner.ConfigBytesRefused, match="contract is unknown"):
        planner.plan_enabled_bytes(
            root=root,
            python=Path(sys.executable),
            home=home,
            state_dir=state,
            before=b"plugins: {}\n",
            desired={},
            enabled_before=False,
        )
    child.assert_not_called()
    assert not list(state.iterdir())


def test_private_shadow_modes_cleanup_and_stderr_redaction(tmp_path, monkeypatch):
    from hermes_feishu_card.install import plugin_config_bytes as planner
    import stat
    import subprocess

    root, home, state = tmp_path / "root", tmp_path / "home", tmp_path / "state"
    for directory in (root, home, state):
        directory.mkdir()
    before = b"private: SYNTHETIC-CONFIG-SECRET\nplugins: {}\n"
    (home / "config.yaml").write_bytes(before)
    monkeypatch.setattr(planner, "verify_family", lambda *args: None)

    def failed_child(argv, **kwargs):
        shadow = Path(argv[-1])
        if os.name != "nt":
            assert stat.S_IMODE(shadow.stat().st_mode) == 0o700
            assert stat.S_IMODE(shadow.parent.stat().st_mode) == 0o700
            assert stat.S_IMODE((shadow / "config.yaml").stat().st_mode) == 0o600
            assert stat.S_IMODE((shadow / "request.json").stat().st_mode) == 0o600
        request = json.loads((shadow / "request.json").read_text())
        assert request["family"] in planner.FAMILIES
        assert request["sources"] == planner.FAMILIES[request["family"]]
        assert kwargs["env"] == planner.isolated_child_env(
            shadow, temp_dir=shadow / "tmp"
        )
        # This older/unknown writer is not the verified v1.0.3 boot gate.
        assert "HERMES_INSTALL_ROOT" not in kwargs["env"]
        assert "HERMES_DISABLE_LAZY_INSTALLS" not in kwargs["env"]
        assert "SYNTHETIC-CONFIG-SECRET" not in repr(argv)
        return subprocess.CompletedProcess(argv, 73, stderr=b"SYNTHETIC-STDERR-SECRET")

    monkeypatch.setattr(planner.subprocess, "run", failed_child)
    with pytest.raises(planner.ConfigBytesRefused) as caught:
        planner.plan_enabled_bytes(
            root=root,
            python=Path(sys.executable),
            home=home,
            state_dir=state,
            before=before,
            desired={},
            enabled_before=False,
        )
    assert "SECRET" not in str(caught.value)
    assert not list(state.iterdir())
    assert (home / "config.yaml").read_bytes() == before
    assert "SYNTHETIC" not in repr(planner.ConfigBytesPlan(before, root, "fixed"))


def test_isolated_child_environment_is_bounded_and_windows_home_safe(tmp_path, monkeypatch):
    from hermes_feishu_card.install import plugin_config_bytes as planner

    home = tmp_path / "home with spaces" / "用户"
    root = tmp_path / "checkout with spaces"
    monkeypatch.setenv("HFC_PRIVATE_SECRET", "do-not-inherit")
    # Keep pathlib and pytest on the real host while this module takes its Windows branch.
    windows_os = SimpleNamespace(**{**vars(planner.os), "name": "nt"})
    monkeypatch.setattr(planner, "os", windows_os)
    monkeypatch.setenv("SYSTEMROOT", r"C:\Windows")
    monkeypatch.setenv("WINDIR", r"C:\Windows")
    monkeypatch.setenv("COMSPEC", r"C:\Windows\System32\cmd.exe")
    monkeypatch.setenv("PATHEXT", ".COM;.EXE;.BAT;.CMD")
    monkeypatch.setenv("PATH", r"C:\Windows\System32")
    monkeypatch.setenv("TEMP", r"C:\private-temp")
    monkeypatch.setenv("TMP", r"C:\private-temp")
    environment = planner.isolated_child_env(
        home, install_root=root, temp_dir=home / "tmp", include_path=True
    )
    assert environment["HOME"] == environment["HERMES_HOME"] == str(home)
    assert environment["USERPROFILE"] == str(home)
    assert environment["HERMES_INSTALL_ROOT"] == str(root)
    assert "HERMES_DISABLE_LAZY_INSTALLS" not in environment
    assert environment["TEMP"] == environment["TMP"] == str(home / "tmp")
    assert environment["SYSTEMROOT"] == environment["WINDIR"] == r"C:\Windows"
    assert environment["COMSPEC"] == r"C:\Windows\System32\cmd.exe"
    assert environment["PATH"] == r"C:\Windows\System32"
    assert "HFC_PRIVATE_SECRET" not in environment


def test_isolated_child_environment_disables_lazy_installs_for_pinned_admin_children(
    tmp_path, monkeypatch
):
    from hermes_feishu_card.install import plugin_config_bytes as planner

    home = tmp_path / "home"
    root = tmp_path / "checkout"
    v102_root = tmp_path / "checkout-102"
    legacy_root = tmp_path / "legacy"
    monkeypatch.delenv("HERMES_DISABLE_LAZY_INSTALLS", raising=False)
    monkeypatch.setattr(
        planner, "verify_family",
        lambda candidate, family: None if (candidate, family) in (
            (root, "pm-103"), (v102_root, "pm-102")
        )
        else (_ for _ in ()).throw(planner.ConfigBytesRefused("unknown")),
    )

    admin = planner.isolated_child_env(home, install_root=root, include_path=True)
    v102 = planner.isolated_child_env(
        home, install_root=v102_root, include_path=True
    )
    legacy = planner.isolated_child_env(
        home, install_root=legacy_root, include_path=True
    )
    ordinary = planner.isolated_child_env(home, include_path=True)

    assert admin["HERMES_DISABLE_LAZY_INSTALLS"] == "1"
    assert v102["HERMES_DISABLE_LAZY_INSTALLS"] == "1"
    assert "HERMES_DISABLE_LAZY_INSTALLS" not in legacy
    assert "HERMES_DISABLE_LAZY_INSTALLS" not in ordinary
    assert "HERMES_DISABLE_LAZY_INSTALLS" not in os.environ


def test_private_child_neutralizes_platform_version_probe(tmp_path):
    from hermes_feishu_card.install import plugin_config_bytes as planner

    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "request.json").write_text(json.dumps({
        "real_home": str(tmp_path / "real"),
        "family": "pm-0224",
        "sources": {},
        "desired": {},
        "enabled_before": False,
    }))
    setup = planner._CHILD.split("root=Path(sys.argv[1])", 1)[0]
    setup = setup.replace("sys.platform=='win32'", "True")
    probe = setup + "\nassert platform._syscmd_ver('a','b','c') == ('a','b','c')\n"
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe, str(tmp_path), str(shadow)],
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr


def test_git_audit_accepts_only_the_exact_bound_windows_argv(tmp_path):
    from hermes_feishu_card.install import plugin_config_bytes as planner

    root, home = tmp_path / "checkout with spaces", tmp_path / "shadow"
    root.mkdir()
    home.mkdir()
    git = r"C:\Program Files\Git\cmd\git.exe"
    (home / "request.json").write_text(json.dumps({
        "real_home": str(tmp_path / "real"),
        "family": "pm-0224",
        "sources": {},
        "git": git,
        "desired": {},
        "enabled_before": False,
    }))
    setup = planner._CHILD.split("for name,digest in request['sources'].items():", 1)[0]
    setup = setup.replace(
        "and sys.platform=='win32' and isinstance(command,str)",
        "and isinstance(command,str)",
    )
    expected = [git, "-C", str(root), "rev-parse", "HEAD"]
    accepted = setup + (
        "\nscope={'__name__':'hermes_cli.boot_bootstrap','audit':audit,"
        "'subprocess':subprocess,'root':root,'expected':" + repr(expected) + "}\n"
        "exec(\"def read_git_head():\\n"
        "    audit('subprocess.Popen',(expected[0],expected,str(root),{}))\\n"
        "    audit('subprocess.Popen',(expected[0],subprocess.list2cmdline(expected),str(root),{}))\",scope)\n"
        "scope['read_git_head']()\n(home/'accepted').write_text('yes')\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", accepted, str(root), str(home)],
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert (home / "accepted").read_text() == "yes"

    refused = setup + (
        "\nscope={'__name__':'hermes_cli.boot_bootstrap','audit':audit,"
        "'subprocess':subprocess,'root':root,'expected':" + repr(expected) + "}\n"
        "exec(\"def read_git_head():\\n"
        "    audit('subprocess.Popen',(expected[0],expected+['--format=evil'],str(root),{}))\",scope)\n"
        "scope['read_git_head']()\n(home/'continued').write_text('bad')\n"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", refused, str(root), str(home)],
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 73
    assert not (home / "continued").exists()


@pytest.mark.parametrize("family", ["pm-0224", "pm-0225", "pm-0226", "pm-0227", "pm-0230", "pm-0231", "pm-0232", "pm-0233", "pm-0234", "pm-0235"])
def test_profile_guard_hard_stops_caught_forbidden_call(tmp_path, family):
    """A real child must not resume after an upstream catch disables profiling."""
    import subprocess
    from hermes_feishu_card.install import plugin_config_bytes as planner

    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "request.json").write_text(
        json.dumps({
            "real_home": str(tmp_path / "real"),
            "family": family,
            "sources": planner.FAMILIES[family],
            "desired": {},
            "enabled_before": False,
        })
    )
    sentinel = shadow / "forbidden-body"
    # Exercise the actual installed guard prefix, before any upstream import.
    guard = planner._CHILD.split("for name,digest in request['sources'].items():", 1)[0]
    probe = (
        guard
        + """
scope={'__name__':'providers','sentinel':home/'forbidden-body'}
exec("def _discover_providers():\\n    sentinel.write_text('executed')",scope)
try:
    scope['_discover_providers']()
except BaseException:
    pass
scope['_discover_providers']()
(home/'continued').write_text('continued')
"""
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe, str(tmp_path), str(shadow)],
        env=planner.isolated_child_env(shadow),
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 73
    assert not sentinel.exists()
    assert not (shadow / "continued").exists()
    marker = b"HFC_CONFIG_PLAN_DENY "
    line = next(line for line in result.stderr.splitlines() if line.startswith(marker))
    assert json.loads(line[len(marker):]) == {"reason": "plugin-load", "stage": "profile"}


def test_source_binding_failure_after_enable_preserves_unowned_bytes(
    planned, monkeypatch
):
    binding, preimage, _, official = planned
    checks = 0

    def verify():
        nonlocal checks
        checks += 1
        if checks == 2:
            from hermes_feishu_card.install.plugin_config_bytes import (
                ConfigBytesRefused,
            )

            raise ConfigBytesRefused("official config writer source changed")

    monkeypatch.setattr(
        plugin,
        "_plan_enabled_config_bytes",
        lambda *a: SimpleNamespace(
            postimage=official,
            verify_source=verify,
            matches_expected=lambda expected: yaml.safe_load(official) == expected,
        ),
    )

    def enable(candidate):
        candidate.config_path.write_bytes(b"# concurrent source change\r\n" + official)
        return 0

    monkeypatch.setattr(plugin, "_run_official_enable", enable)
    with pytest.raises(plugin.PluginConfigRefused, match="writer contract is unknown"):
        plugin.enable_plugin(binding, preimage)
    assert binding.config_path.read_bytes().startswith(
        b"# concurrent source change\r\n"
    )
    assert preimage.backup_path.is_file()


def test_0226_home_uses_existing_runtime_binding(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from hermes_feishu_card.install import plugin, plugin_config_bytes as writer
    root, home = tmp_path / 'root', tmp_path / 'home'
    runtime = tmp_path / 'runtime'
    python = runtime / 'bin' / 'python'
    python.parent.mkdir(parents=True)
    python.write_bytes(b'fixture')
    home.mkdir()
    calls = []
    def binding(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(runtime_python=python, hermes_home=home)
    monkeypatch.setattr(plugin, 'resolve_runtime_binding', binding)
    assert writer.resolve_0226_home(root, python) == home
    assert calls == [dict(checkout_root=root, hermes_home=None, profile_id=None)]


def test_0226_home_rejects_a_different_runtime(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from hermes_feishu_card.install import plugin, plugin_config_bytes as writer
    first, second = tmp_path / 'first/bin/python', tmp_path / 'second/bin/python'
    for python in (first, second):
        python.parent.mkdir(parents=True)
        python.write_bytes(b'fixture')
    monkeypatch.setattr(plugin, 'resolve_runtime_binding', lambda **kwargs:
                        SimpleNamespace(runtime_python=first, hermes_home=tmp_path))
    with pytest.raises(writer.ConfigBytesRefused) as error:
        writer.resolve_0226_home(tmp_path, second)
    assert error.value.code == 'backend-runtime-mismatch'


def test_verify_0226_admission_selects_config_version_by_family(tmp_path, monkeypatch):
    """pm-0231 sources require stamp 53; equal-content copies must not enable it."""
    import copy as copy_module
    from hermes_feishu_card.install import plugin_config_bytes as planner

    root = tmp_path / "hermes"
    root.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    config_bytes = b"plugins: {}\n_config_version: {version}\n"

    class _FakeIO:
        def __init__(self, version):
            self.version = version

        def read_file_state(self, path, **kwargs):
            stamp = ("52" if type(self.version) is int and self.version == 52 else
                     "53" if type(self.version) is int and self.version == 53 else
                     repr(self.version))
            return None, config_bytes.replace(b"{version}", stamp.encode()), None

    fake = _FakeIO(52)
    monkeypatch.setattr(
        "hermes_feishu_card.install.posix_transaction.read_file_state",
        fake.read_file_state,
    )
    captured = {}

    def _fake_backend(root, python, home, *, sources=None):
        captured["sources"] = sources
        return object()

    monkeypatch.setattr(
        "hermes_feishu_card.install.config_backend_0226.verify_file_backend",
        _fake_backend,
    )
    monkeypatch.setattr(
        planner, "resolve_0226_home", lambda root, python: home, raising=False
    )

    # Default (None sources): 52 accepted, 53 refused.
    fake.version = 52
    planner.verify_0226_admission(root, Path("/usr/bin/python3"), home)
    assert captured["sources"] is None
    fake.version = 53
    with pytest.raises(planner.ConfigBytesRefused) as caught:
        planner.verify_0226_admission(root, Path("/usr/bin/python3"), home)
    assert caught.value.code == "upstream-migration-required"

    # The exact pm-0231 mapping: 53 accepted, 52 refused.
    fake.version = 53
    planner.verify_0226_admission(
        root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0231"]
    )
    assert captured["sources"] == planner.FAMILIES["pm-0231"]
    fake.version = 52
    with pytest.raises(planner.ConfigBytesRefused):
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0231"]
        )

    # The exact pm-0232 mapping is the same stamp-53 gate.
    fake.version = 53
    planner.verify_0226_admission(
        root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0232"]
    )
    assert captured["sources"] == planner.FAMILIES["pm-0232"]
    fake.version = 52
    with pytest.raises(planner.ConfigBytesRefused):
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0232"]
        )

    # The exact pm-0233 through pm-0235 mappings require stamp 54.
    for family in ("pm-0233", "pm-0234", "pm-0235"):
        fake.version = 54
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES[family]
        )
        assert captured["sources"] == planner.FAMILIES[family]
        fake.version = 53
        with pytest.raises(planner.ConfigBytesRefused):
            planner.verify_0226_admission(
                root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES[family]
            )

    # The exact pm-0236 mapping requires stamp 56.
    fake.version = 56
    planner.verify_0226_admission(
        root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0236"]
    )
    assert captured["sources"] == planner.FAMILIES["pm-0236"]
    fake.version = 54
    with pytest.raises(planner.ConfigBytesRefused):
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0236"]
        )

    # An equal-content copy of the 0231 mapping satisfies dict equality but the
    # file/source proof still runs against the disk; the version gate matches.
    equal_copy = copy_module.deepcopy(planner.FAMILIES["pm-0231"])
    fake.version = 53
    planner.verify_0226_admission(
        root, Path("/usr/bin/python3"), home, sources=equal_copy
    )

    # An unknown mapping keeps the historical 52 requirement.
    fake.version = 53
    unknown = dict(planner.FAMILIES["pm-0231"])
    unknown["hermes_cli/unknown_extra.py"] = "0" * 64
    with pytest.raises(planner.ConfigBytesRefused):
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home, sources=unknown
        )

    # Non-integer and float stamps are refused in both modes.
    fake.version = 53.0
    with pytest.raises(planner.ConfigBytesRefused):
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home, sources=planner.FAMILIES["pm-0231"]
        )
    fake.version = 52
    with pytest.raises(planner.ConfigBytesRefused):
        planner.verify_0226_admission(
            root, Path("/usr/bin/python3"), home,
            sources=planner.FAMILIES["pm-0231"],
        )


def test_pm103_boot_gate_uses_modern_official_imports():
    """A newly boot-gated family must use v1.0.3's config/utils layout."""
    from hermes_feishu_card.install import plugin_config_bytes as planner

    tree = ast.parse(planner._CHILD)
    provider_families = None
    utils_families = None
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Compare)
            and isinstance(node.test.ops[0], ast.In)
            and isinstance(node.test.comparators[0], ast.Tuple)
            and len(node.body) == 1
            and isinstance(node.body[0], ast.Assign)
            and isinstance(node.body[0].targets[0], ast.Name)
            and node.body[0].targets[0].id == "config"
        ):
            provider_families = {
                element.value for element in node.test.comparators[0].elts
            }
        if (
            isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id == "utils_source"
            and isinstance(node.value, ast.IfExp)
            and isinstance(node.value.test, ast.Compare)
            and isinstance(node.value.test.ops[0], ast.In)
            and isinstance(node.value.test.comparators[0], ast.Tuple)
        ):
            utils_families = {
                element.value for element in node.value.test.comparators[0].elts
            }
            assert node.value.orelse.value == "utils.py"

    assert "pm-103" in planner.BOOT_GATE_FAMILIES
    assert "pm-103" in provider_families
    assert "pm-103" in utils_families


def test_pm103_boot_gate_request_and_stale_schema_refused_before_child(
    tmp_path, monkeypatch
):
    """The child plan must carry boot_gate, and a stale stamp must not start it."""
    from hermes_feishu_card.install import config_backend_0226
    from hermes_feishu_card.install import plugin_config_bytes as planner

    root = tmp_path / "checkout"
    home = tmp_path / "home"
    state = tmp_path / "state"
    for directory in (root, home, state):
        directory.mkdir()

    monkeypatch.setattr(
        planner, "verify_family",
        lambda _root, family: None if family == "pm-103"
        else (_ for _ in ()).throw(planner.ConfigBytesRefused("unknown")),
    )

    class Proof:
        def verify(self):
            pass

    monkeypatch.setattr(
        config_backend_0226, "verify_file_backend",
        lambda *_args, **_kwargs: Proof(),
    )
    captured = {}

    def fake_run(command, **_kwargs):
        shadow = Path(command[-1])
        captured.update(
            json.loads((shadow / "request.json").read_text(encoding="utf-8"))
        )
        (shadow / "config.yaml").write_bytes(
            b"_config_version: 58\nplugins:\n  enabled: []\n  disabled: []\n"
        )
        return subprocess.CompletedProcess(command, 0, b"", b"")

    monkeypatch.setattr(planner.subprocess, "run", fake_run)
    plan = planner._plan_enabled_bytes(
        root=root, python=Path(sys.executable), home=home, state_dir=state,
        before=b"_config_version: 58\nplugins: {}\n",
        desired={"plugins": {"enabled": [], "disabled": []}},
        enabled_before=False, historical_migration=None,
    )
    assert plan.family == "pm-103"
    assert captured["family"] == "pm-103"
    assert captured["boot_gate"] is True
    assert captured["historical_migration"] is None

    def forbidden(*_args, **_kwargs):
        raise AssertionError("stale schema must not launch the writer child")

    monkeypatch.setattr(planner.subprocess, "run", forbidden)
    with pytest.raises(planner.ConfigBytesRefused) as caught:
        planner._plan_enabled_bytes(
            root=root, python=Path(sys.executable), home=home, state_dir=state,
            before=b"_config_version: 57\nplugins: {}\n",
            desired={"plugins": {"enabled": [], "disabled": []}},
            enabled_before=False, historical_migration=None,
        )
    assert caught.value.code == "upstream-migration-required"
