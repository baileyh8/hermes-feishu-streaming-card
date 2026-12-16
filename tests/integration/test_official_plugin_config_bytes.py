"""Exact private planning versus the pinned official command, without Gateway.

These tests deliberately do not replace the planner or official enable process.
The shared runtime is an ordinary wheel; inputs are the existing CI source roots.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

from hermes_feishu_card.install import plugin, plugin_config_bytes
from test_legacy_observer_install import official_runtime  # noqa: F401


ROOTS = {
    "fixed": ("HFC_FIXED_TAG_SOURCE_ROOT", "3c27eb6234bf91b8ceee9e9071591b31e9b148cb"),
    "pm": ("HFC_LEGACY_PLUGIN_SOURCE_ROOT", "d923a5eb487a17c0a68801bba9ef0f56c81040a8"),
    "pm-main": (
        "HFC_CONFIG_WRITER_PM_MAIN_ROOT",
        "0ab43d4f67e41be75f4f6c0fa14a86dbcfd3e5b3",
    ),
    "reported-cf4": ("HFC_CONFIG_WRITER_CF4_ROOT", "cf4f3a7396814ffcaef69d9af09f7cfdade3ddbe"),
    "rc2": ("HFC_CONFIG_WRITER_RC2_ROOT", "f83b4df3ce1ab2ec62f1e0e90f22e0a1db21cb68"),
    # The reported image source is 297552a9..., but this shared CI fixture
    # carries the same 13 writer files at 7bda2a...; both are pinned below by
    # the exact hashes in FAMILIES["pm-0221"].
    "pm-0221": ("HFC_CONFIG_WRITER_0221_ROOT", "7bda2a3368024f7ae1c70cef16583e7c2c891674"),
    "pm-0224": ("HFC_CONFIG_WRITER_0224_ROOT", "4d04303818b61bf3aa09278af48356315515965b"),
    "pm-0225": ("HFC_CONFIG_WRITER_0225_ROOT", "bf0203a794a07aac3ff764972ab9087baa4e4f4e"),
    "pm-0226": ("HFC_CONFIG_WRITER_0226_ROOT", "f0d94882e89ab8d4098b5bb2f166adfb9ee0a0ab"),
    "pm-0227": ("HFC_CONFIG_WRITER_0227_ROOT", "b200f5bc60e31588ba2cb60e288029c4a54ba5fa"),
    "pm-0230": ("HFC_CONFIG_WRITER_0230_ROOT", "2bd378ed1b8d6bf2192cb26e0a55ff3091e6bd19"),
    "pm-0231": ("HFC_CONFIG_WRITER_0231_ROOT", "3b421578588243f920886e6fe79a6faa87ea026e"),
    "pm-0232": ("HFC_CONFIG_WRITER_0232_ROOT", "ae2a81ccc00e9b7c06301523e5bb09608397149c"),
    "pm-0233": ("HFC_CONFIG_WRITER_0233_ROOT", "caafe5389ae585ef77387a962aee05b1bcf17029"),
    "pm-0234": ("HFC_CONFIG_WRITER_0234_ROOT", "8fc0374447313e276f6b9a2764bfc750190c966a"),
    "pm-0235": ("HFC_CONFIG_WRITER_0235_ROOT", "a428f5344f777ccafe389c79d5b09384abef1437"),
    "pm-main-4e58": ("HFC_CONFIG_WRITER_MAIN_4E58_ROOT", "4e58c721c8cf9b51c46636ea84ea6a5cb540880a"),
}
EXPECTED_FAMILIES = {"reported-cf4": "pm-0223", "rc2": "pm-0223"}


def _run_with_failure_diagnostic(run, *args, **kwargs):
    """Return the original result; never retry or disclose arbitrary output."""
    try:
        result = run(*args, **kwargs)
    except subprocess.TimeoutExpired as exc:
        stderr = exc.stderr or b""
        if isinstance(stderr, str):
            stderr = stderr.encode("utf-8", errors="replace")
        print(json.dumps({
            "official_enable_timeout_seconds": exc.timeout,
            "stderr_bytes": len(stderr),
            "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
        }, sort_keys=True), flush=True)
        raise
    if result.returncode:
        stderr = result.stderr or b""
        if isinstance(stderr, str):
            stderr = stderr.encode("utf-8", errors="replace")
        missing = re.findall(
            rb"(?m)^ModuleNotFoundError: No module named '([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)'\r?$",
            stderr,
        )
        print(
            json.dumps(
                {
                    "official_enable_returncode": result.returncode,
                    "missing_modules": sorted(
                        {name.decode("ascii") for name in missing if len(name) <= 200}
                    ),
                    "stderr_bytes": len(stderr),
                    "stderr_sha256": hashlib.sha256(stderr).hexdigest(),
                },
                sort_keys=True,
            ),
            flush=True,
        )
    return result


def _record_plan_child_failure_diagnostic(monkeypatch):
    """Record only bounded planner-child failure facts; return the real result."""
    original = plugin_config_bytes.subprocess.run

    def recorded(*args, **kwargs):
        command = args[0] if args else kwargs.get("args", ())
        result = original(*args, **kwargs)
        if (
            isinstance(command, (list, tuple))
            and len(command) >= 4
            and list(command[1:3]) == ["-I", "-c"]
            and command[3] == plugin_config_bytes._CHILD
            and result.returncode
        ):
            stderr = result.stderr or b""
            if isinstance(stderr, str):
                stderr = stderr.encode("utf-8", errors="replace")
            trace = _parse_plan_trace(stderr)
            refusal = plugin_config_bytes._child_refusal(
                stderr, result.returncode
            )
            fallback = (
                result.returncode == 73
                and refusal.code == "audit-refused"
                and refusal.stage == "audit"
            ) or (
                result.returncode != 73
                and refusal.code == "child-exit"
                and refusal.stage == "child"
            )
            report = {
                "plan_child_returncode": result.returncode,
                "plan_child_stderr_bytes": len(stderr),
                "deny_envelope_valid": not fallback,
            }
            if trace is not None:
                report["plan_subprocess_trace"] = trace
            if not fallback:
                report.update({
                    "deny_reason": refusal.code,
                    "deny_stage": refusal.stage,
                })
                if refusal.source is not None:
                    report["deny_source"] = refusal.source
            else:
                missing = re.findall(
                    rb"(?m)^ModuleNotFoundError: No module named "
                    rb"'([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)'\r?$",
                    stderr,
                )
                report["plain_exit_missing_modules"] = sorted({
                    name.decode("ascii") for name in missing if len(name) <= 200
                })[:10]
                lines = stderr.splitlines()
                if lines:
                    last = lines[-1].strip()
                    match = re.fullmatch(
                        rb"([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Exit|Interrupt))"
                        rb"(?::.*)?",
                        last,
                    )
                    if match is not None and len(match.group(1)) <= 200:
                        report["plain_exit_exception"] = match.group(1).decode("ascii")
            print(json.dumps(report, sort_keys=True), flush=True)
        return result

    monkeypatch.setattr(plugin_config_bytes.subprocess, "run", recorded)


def _diagnostic_plan_child():
    """Add a bounded trace before the product's subprocess denial."""
    child = plugin_config_bytes._CHILD
    helper = r'''
def _hfc_trace_subprocess(frame, command, executable):
    upstream_modules = {
        'hermes_cli.boot_bootstrap', 'hermes_cli.version_info',
        'hermes_cli.post_update', 'hermes_cli.config',
        'hermes_cli.plugins_cmd', 'hermes_cli.plugins_cmd_capabilities',
        'hermes_yaml', 'pm.paths', 'pm._uv', 'pm.install', 'pm.client',
        'pm.environments', 'utils',
    }
    for filename in request.get('sources', {}):
        if filename.endswith('.py'):
            name = filename[:-3].replace('/', '.')
            if name.endswith('.__init__'):
                name = name[:-9]
            if name:
                upstream_modules.add(name)
    upstream_roots = {
        'hermes_cli', 'pm', 'agent', 'providers', 'gateway', 'tools',
        'plugins', 'hermes_feishu_card', 'hermes_platform', 'hermes_constants',
    }
    stdlib = set(getattr(sys, 'stdlib_module_names', ()))
    def safe(value):
        if not isinstance(value, str) or not value or len(value) > 200:
            return None
        try:
            value.encode('ascii')
        except UnicodeEncodeError:
            return None
        return value if all(ch.isalnum() or ch in '._' for ch in value) else None
    def allowed(module):
        return (module == 'sitecustomize' or module in upstream_modules
                or module.split('.', 1)[0] in upstream_roots
                or module.split('.', 1)[0] in stdlib)
    def describe(candidate):
        if candidate is None:
            return {'module': 'unknown', 'function': 'unknown', 'qualname': 'unknown'}
        module = safe(candidate.f_globals.get('__name__', ''))
        if module is None or module in {'__main__', 'subprocess'} or not allowed(module):
            return {'module': 'unknown', 'function': 'unknown', 'qualname': 'unknown'}
        raw_function = candidate.f_code.co_name
        function = 'module_scope' if raw_function == '<module>' else (safe(raw_function) or 'unknown')
        raw_qualname = getattr(candidate.f_code, 'co_qualname', None)
        qualname = 'module_scope' if raw_qualname == '<module>' else (safe(raw_qualname) or function)
        return {'module': module, 'function': function, 'qualname': qualname}
    caller_frames = []
    current = frame
    while current is not None and len(caller_frames) < 3:
        module = safe(current.f_globals.get('__name__', ''))
        if module not in {'__main__', 'subprocess'}:
            caller_frames.append(describe(current))
        current = current.f_back
    first = caller_frames[0] if caller_frames else {
        'module': 'unknown', 'function': 'unknown', 'qualname': 'unknown'
    }
    git = request.get('git')
    matches = False
    if isinstance(git, str) and git:
        expected = [git, '-C', str(root), 'rev-parse', 'HEAD']
        matches = command == expected
        if not matches and sys.platform == 'win32' and isinstance(command, str):
            matches = command == subprocess.list2cmdline(expected)
    source = f"{first['module']}.{first['qualname']}" if first['module'] != 'unknown' else 'unknown'
    report = {
        'caller_module': first['module'],
        'caller_function': first['function'],
        'caller_qualname': first['qualname'],
        'caller_frames': caller_frames,
        'command_kind': safe(type(command).__name__) or 'other',
        'command_matches_boot_git': matches,
        'executable_is_none': executable is None,
        'executable_kind': 'none' if executable is None else (safe(type(executable).__name__) or 'other'),
    }
    sys.stderr.write('HFC_CONFIG_PLAN_TRACE ' + json.dumps(report, sort_keys=True, separators=(',', ':')) + '\n')
    sys.stderr.flush()
    return source
'''
    marker = "def audit(event,args):"
    assert child.count(marker) == 1
    child = child.replace(marker, helper + "\n" + marker, 1)
    denial = "            deny('subprocess','process')"
    assert child.count(denial) == 1
    return child.replace(
        denial,
        "            source = _hfc_trace_subprocess(frame, args[1], args[0])\n"
        "            deny('subprocess','process',source)\n",
        1,
    )


def _parse_plan_trace(stderr):
    prefix = b"HFC_CONFIG_PLAN_TRACE "
    upstream_modules = {
        "hermes_cli.boot_bootstrap", "hermes_cli.version_info",
        "hermes_cli.post_update", "hermes_cli.config",
        "hermes_cli.plugins_cmd", "hermes_cli.plugins_cmd_capabilities",
        "hermes_yaml", "pm.paths", "pm._uv", "pm.install", "pm.client",
        "pm.environments", "utils",
    }
    for sources in plugin_config_bytes.FAMILIES.values():
        for filename in sources:
            if filename.endswith(".py"):
                name = filename[:-3].replace("/", ".")
                if name.endswith(".__init__"):
                    name = name[:-9]
                if name:
                    upstream_modules.add(name)
    upstream_roots = {
        "hermes_cli", "pm", "agent", "providers", "gateway", "tools",
        "plugins", "hermes_feishu_card", "hermes_platform", "hermes_constants",
    }
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    stdlib.update({
        "os", "platform", "uuid", "subprocess", "sys", "pathlib",
        "importlib", "json", "hashlib", "stat", "shutil", "tempfile",
        "re", "io", "asyncio", "sitecustomize",
    })
    def allowed_module(value):
        return value == "unknown" or (
            isinstance(value, str)
            and len(value) <= 200
            and re.fullmatch(r"[A-Za-z0-9_.]+", value) is not None
            and (
                value == "sitecustomize"
                or value in upstream_modules
                or value.split(".", 1)[0] in upstream_roots
                or value.split(".", 1)[0] in stdlib
            )
        )
    string_fields = {"caller_module", "caller_function", "caller_qualname"}
    type_fields = {"command_kind", "executable_kind"}
    bool_fields = {"command_matches_boot_git", "executable_is_none"}
    for line in stderr.splitlines():
        if not line.startswith(prefix):
            continue
        try:
            payload = json.loads(line[len(prefix):].decode("ascii"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if type(payload) is not dict or set(payload) != (
            string_fields | type_fields | bool_fields | {"caller_frames"}
        ):
            continue
        safe = {}
        valid = True
        for name in string_fields:
            value = payload[name]
            if (
                not isinstance(value, str)
                or len(value) > 200
                or not re.fullmatch(r"[A-Za-z0-9_.]+", value)
            ):
                valid = False
                break
            if name == "caller_module" and not allowed_module(value):
                valid = False
                break
            safe[name] = value
        if safe.get("caller_module") == "unknown" and (
            safe.get("caller_function") != "unknown"
            or safe.get("caller_qualname") != "unknown"
        ):
            valid = False
        frames = payload.get("caller_frames")
        if not isinstance(frames, list) or len(frames) > 3:
            valid = False
        else:
            safe_frames = []
            for frame in frames:
                if type(frame) is not dict or set(frame) != {
                    "module", "function", "qualname",
                }:
                    valid = False
                    break
                module = frame["module"]
                function = frame["function"]
                qualname = frame["qualname"]
                if not allowed_module(module):
                    valid = False
                    break
                if (
                    not isinstance(function, str)
                    or len(function) > 200
                    or not re.fullmatch(r"[A-Za-z0-9_.]+", function)
                    or not isinstance(qualname, str)
                    or len(qualname) > 200
                    or not re.fullmatch(r"[A-Za-z0-9_.]+", qualname)
                ):
                    valid = False
                    break
                if module == "unknown" and (function != "unknown" or qualname != "unknown"):
                    valid = False
                    break
                safe_frames.append({
                    "module": module, "function": function, "qualname": qualname,
                })
            if valid:
                safe["caller_frames"] = safe_frames
        for name in type_fields:
            value = payload[name]
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_]+", value):
                valid = False
                break
            safe[name] = value
        for name in bool_fields:
            if type(payload[name]) is not bool:
                valid = False
                break
            safe[name] = payload[name]
        if valid:
            return safe
    return None



def test_plan_trace_executes_module_scope_and_keeps_unknown_private():
    import ast
    import io
    from types import SimpleNamespace

    child = ast.parse(_diagnostic_plan_child())
    function = next(node for node in child.body if isinstance(node, ast.FunctionDef)
                    and node.name == "_hfc_trace_subprocess")
    stream = io.StringIO()
    namespace = {
        "sys": SimpleNamespace(stderr=stream, platform=sys.platform,
                               stdlib_module_names=getattr(sys, "stdlib_module_names", ())),
        "request": {"git": None, "sources": {"hermes_cli/config.py": "fixed"}},
        "root": Path("/unused-trace-root"), "subprocess": subprocess, "json": json,
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]),
                 "<isolated-trace-function>", "exec"), namespace)
    frame = SimpleNamespace(
        f_globals={"__name__": "hermes_cli.config"},
        f_code=SimpleNamespace(co_name="<module>", co_qualname="<module>"),
        f_back=None,
    )
    trace = namespace["_hfc_trace_subprocess"]
    assert trace(frame, ["unmatched"], None) == "hermes_cli.config.module_scope"
    report = _parse_plan_trace(stream.getvalue().encode("ascii"))
    assert report["caller_frames"] == [{
        "module": "hermes_cli.config", "function": "module_scope",
        "qualname": "module_scope",
    }]
    frame.f_globals["__name__"] = "PRIVATE_MODULE_CANARY"
    stream.seek(0)
    stream.truncate(0)
    assert trace(frame, ["unmatched"], None) == "unknown"
    assert "PRIVATE_MODULE_CANARY" not in stream.getvalue()


def _plan_with_failure_diagnostic(plan, **kwargs):
    """Preserve the original refusal while exposing only sanitized fields."""
    try:
        return plan(**kwargs)
    except plugin_config_bytes.ConfigBytesRefused as exc:
        report = {
            "plan_failure_code": exc.code,
            "plan_failure_stage": exc.stage,
        }
        if exc.source is not None:
            report["plan_failure_source"] = exc.source
        print(json.dumps(report, sort_keys=True), flush=True)
        raise


def test_plan_child_failure_diagnostic_is_bounded_and_redacted(
    tmp_path, monkeypatch, capsys
):
    secret = "PRIVATE-CANARY"
    compile(_diagnostic_plan_child(), "<diagnostic-child>", "exec")
    valid_stderr = (
        b"HFC_CONFIG_PLAN_DENY "
        b'{"reason":"plugin-load","source":"hermes_cli/example.py",'
        b'"stage":"profile"}\n'
        + secret.encode()
    )
    invalid_stderr = (
        b'HFC_CONFIG_PLAN_TRACE {"caller_function":"read_git_head",'
        b'"caller_module":"PRIVATE-CANARY",'
        b'"caller_qualname":"read_git_head","command_kind":"str",'
        b'"command_matches_boot_git":false,"executable_is_none":true,'
        b'"executable_kind":"none"}\n'
        b'HFC_CONFIG_PLAN_TRACE {"caller_function":"popen",'
        b'"caller_module":"os","caller_qualname":"popen",'
        b'"caller_frames":['
        b'{"function":"popen","module":"os","qualname":"popen"},'
        b'{"function":"_syscmd_ver","module":"platform","qualname":"_syscmd_ver"},'
        b'{"function":"uuid4","module":"uuid","qualname":"uuid4"}],'
        b'"command_kind":"str",'
        b'"command_matches_boot_git":false,"executable_is_none":true,'
        b'"executable_kind":"none"}\n'
        b"ModuleNotFoundError: No module named 'ruamel.yaml'\n"
        b"ModuleNotFoundError: No module named 'bad/" + secret.encode() + b"'\n"
        b"ModuleNotFoundError: No module named '" + b"a" * 201 + b"'\n"
        b"OSError: " + secret.encode() + b" C:\\private\\path\n"
    )
    current = [subprocess.CompletedProcess([], 73, stderr=valid_stderr)]
    monkeypatch.setattr(
        plugin_config_bytes.subprocess, "run", lambda *args, **kwargs: current[0]
    )
    _record_plan_child_failure_diagnostic(monkeypatch)
    command = [sys.executable, "-I", "-c", plugin_config_bytes._CHILD, str(tmp_path)]

    returned = plugin_config_bytes.subprocess.run(command)
    assert returned is current[0]
    report = json.loads(capsys.readouterr().out)
    assert report == {
        "deny_envelope_valid": True,
        "deny_reason": "plugin-load",
        "deny_source": "hermes_cli/example.py",
        "deny_stage": "profile",
        "plan_child_returncode": 73,
        "plan_child_stderr_bytes": len(valid_stderr),
    }

    current[0] = subprocess.CompletedProcess([], 1, stderr=invalid_stderr)
    returned = plugin_config_bytes.subprocess.run(command)
    assert returned is current[0]
    report = json.loads(capsys.readouterr().out)
    assert report == {
        "deny_envelope_valid": False,
        "plan_child_returncode": 1,
        "plan_child_stderr_bytes": len(invalid_stderr),
        "plain_exit_exception": "OSError",
        "plain_exit_missing_modules": ["ruamel.yaml"],
        "plan_subprocess_trace": {
            "caller_function": "popen",
            "caller_module": "os",
            "caller_qualname": "popen",
            "caller_frames": [
                {"function": "popen", "module": "os", "qualname": "popen"},
                {"function": "_syscmd_ver", "module": "platform", "qualname": "_syscmd_ver"},
                {"function": "uuid4", "module": "uuid", "qualname": "uuid4"},
            ],
            "command_kind": "str",
            "command_matches_boot_git": False,
            "executable_is_none": True,
            "executable_kind": "none",
        },
    }
    assert secret not in json.dumps(report)

    refusal = plugin_config_bytes.ConfigBytesRefused(
        "official config byte plan failed",
        code="plugin-load",
        stage="profile",
        source="hermes_cli/example.py",
    )
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused) as caught:
        _plan_with_failure_diagnostic(
            lambda **_kwargs: (_ for _ in ()).throw(refusal)
        )
    assert caught.value is refusal
    report = json.loads(capsys.readouterr().out)
    assert report == {
        "plan_failure_code": "plugin-load",
        "plan_failure_source": "hermes_cli/example.py",
        "plan_failure_stage": "profile",
    }
    assert secret not in json.dumps(report)


@pytest.fixture
def official_enable_diagnostics(monkeypatch):
    from hermes_feishu_card.install import config_backend_0226 as backend
    original_probe = backend._run_child_probe
    def without_pm_toolchain_port(root, python, home, env, layers, sources):
        # The readonly native selector needs no PM toolchain. Keep the fixture's
        # startup injection out of this child; production source guards remain
        # untouched, and actual official enable still uses the real PM port.
        return original_probe(root, python, home,
                              {**env, "HFC_TEST_NO_PM_TOOLCHAIN_PORT": "1"}, layers, sources)
    monkeypatch.setattr(backend, "_run_child_probe", without_pm_toolchain_port)
    original = subprocess.run

    def recorded(*args, **kwargs):
        command = args[0] if args else kwargs.get("args", ())
        if (
            isinstance(command, (list, tuple))
            and len(command) >= 11
            and list(command[1:5]) == ["-I", "-X", "utf8", "-c"]
            and command[5] == plugin._OFFICIAL_ENABLE_BOOTSTRAP
            and list(command[-4:]) == ["plugins", "enable", plugin.PLUGIN_KEY, "--no-allow-tool-override"]
        ):
            # This contract measures the real writer's complete byte image,
            # then injects a late failure. Under shared CI load the official
            # PM/activation path can exhaust production's 30s before consent.
            # Keep that production deadline and unknown-image guard unchanged;
            # this private, offline fixture has one bounded 90s writer budget.
            assert kwargs.get("timeout") == 30
            kwargs["timeout"] = 90
            return _run_with_failure_diagnostic(original, *args, **kwargs)
        return original(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", recorded)


@pytest.mark.parametrize("missing", [True, False])
def test_official_failure_diagnostic_redacts_real_child_output(capsys, missing):
    secret = "SYNTHETIC-PRIVATE-CONFIG-SECRET"
    stderr = (
        secret
        + "\n"
        + (
            "ModuleNotFoundError: No module named 'cryptography.hazmat'\n"
            if missing
            else "ModuleNotFoundError: No module named 'bad/" + secret + "'\n"
        )
    )
    calls = []

    def once(*args, **kwargs):
        calls.append(args)
        return subprocess.run(*args, **kwargs)

    result = _run_with_failure_diagnostic(
        once,
        [
            sys.executable,
            "-I",
            "-c",
            "import sys;sys.stdout.write('"
            + secret
            + "');sys.stderr.write("
            + repr(stderr)
            + ");sys.exit(7)",
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 7
    assert len(calls) == 1
    assert result.stderr == stderr  # The caller still receives the original result.
    output = capsys.readouterr().out
    assert secret not in output
    report = json.loads(output)
    assert report == {
        "official_enable_returncode": 7,
        "missing_modules": ["cryptography.hazmat"] if missing else [],
        "stderr_bytes": len(stderr.encode()),
        "stderr_sha256": hashlib.sha256(stderr.encode()).hexdigest(),
    }


@pytest.mark.parametrize("as_bytes", [False, True])
def test_official_timeout_diagnostic_preserves_exception_and_redacts_output(capsys, as_bytes):
    secret = "SYNTHETIC-PRIVATE-TIMEOUT-SECRET"
    stderr = secret.encode() if as_bytes else secret
    failure = subprocess.TimeoutExpired([secret], 90, output=secret, stderr=stderr)

    def timed_out(*args, **kwargs):
        raise failure

    with pytest.raises(subprocess.TimeoutExpired) as caught:
        _run_with_failure_diagnostic(timed_out)
    assert caught.value is failure
    output = capsys.readouterr().out
    assert secret not in output
    assert json.loads(output) == {
        "official_enable_timeout_seconds": 90,
        "stderr_bytes": len(secret.encode()),
        "stderr_sha256": hashlib.sha256(secret.encode()).hexdigest(),
    }


@pytest.mark.parametrize("family,selection,failure", [
    (family, selection, None)
    for family in ROOTS
    for selection in ("fresh", "already", "disabled-canonical", "explicit-values")
] + [
    (family, "fresh", outcome)
    for family in ("pm-0221", "pm-0224", "pm-0225", "pm-0226", "pm-0227", "pm-0230", "pm-0231", "pm-0232", "pm-0233", "pm-0234", "pm-0235")
    for outcome in ("nonzero", "exception", "journal")
])
def test_private_plan_equals_real_official_writer_and_exact_restore(
    official_runtime,  # noqa: F811 - pytest fixture imported by name
    official_enable_diagnostics,
    tmp_path,
    family,
    selection,
    failure,
    monkeypatch,
):
    _, python, _prefix, site, path_file = official_runtime
    variable, expected_head = ROOTS[family]
    configured = os.environ.get(variable)
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: " + variable)
        pytest.skip("pinned writer source missing: " + variable)
    source = Path(configured)
    head = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    assert head == expected_head
    clean = subprocess.run(
        ["git", "-C", str(source), "status", "--porcelain"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert not clean.stdout.strip(), "pinned writer fixture must be clean"
    root, home = tmp_path / "hermes", tmp_path / "home"
    shutil.copytree(source, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    home.mkdir(mode=0o700)
    path_file.write_text(str(root) + "\nimport sys; sys.dont_write_bytecode=True\n")
    enabled = (
        "[z-plugin, hermes-feishu-card, a-plugin]" if selection != "fresh" else "[]"
    )
    disabled = "[keep-disabled, hermes_feishu_card]"
    if selection == "disabled-canonical":
        disabled = "[keep-disabled, hermes_feishu_card, hermes-feishu-card]"
    version = (54 if family in ("pm-0233", "pm-0234", "pm-0235") else
               53 if family in ("pm-0231", "pm-0232") else
               52 if family in ("pm-0226", "pm-0227", "pm-0230") else
               (50 if family in {"fixed", "pm"} else 51))
    original = (
        f"# preserve exact original bytes\r\nplugins:\r\n  enabled: {enabled}\r\n"
        f"  disabled: {disabled}\r\n  isolation: in_process\r\n"
        f'agent:\r\n  max_turns: 100\r\nother: "keep"\r\n_config_version: {version}\r\n'
    ).encode()
    if selection == "explicit-values":
        original = original.replace(
            b"  isolation: in_process\r\n",
            b"  isolation: in_process\r\n  entries:\r\n"
            b"    hermes-feishu-card:\r\n      allow_tool_override: true\r\n"
            b"    keep-plugin:\r\n      enabled: false\r\n      scopes: []\r\n",
        )
    (home / "config.yaml").write_bytes(original)
    if family != "fixed":
        uv = shutil.which("uv")
        assert uv
        project = home / "pm-project"
        project.mkdir()
        (project / "pyproject.toml").write_text(
            '[project]\nname="byte-plan-test"\nversion="1"\nrequires-python=">=3.11"\ndependencies=[]\n[tool.uv]\npackage=false\n'
        )
        subprocess.run(
            [uv, "lock", "--offline"],
            cwd=project,
            check=True,
            capture_output=True,
            timeout=30,
        )
        (home / "hfc-pm-tools.json").write_text(
            json.dumps({"uv": uv, "python": str(python), "project": str(project)})
        )
    # Keep the runtime outside the source tree: a .venv symlink would make the
    # interpreter's sysconfig library roots symlinks under the checkout, which
    # the launch/library boundary deliberately rejects.
    purelib = site
    binding = plugin.HermesRuntimeBinding(
        checkout_root=root,
        runtime_python=python,
        runtime_python_resolved=python.resolve(),
        python_identity="sha256:" + "a" * 64,
        hermes_home=home,
        config_path=home / "config.yaml",
        purelib=purelib,
        platlib=purelib,
    )
    preimage = plugin.prepare_plugin_config(binding)
    desired, enabled_before = plugin._expected_enabled_config(
        plugin._load_config_mapping(original)
    )
    if enabled_before:
        desired, _ = plugin._expected_enabled_config(
            plugin._load_config_mapping(original), preserve_enabled_lists=True
        )
    plan = _plan_with_failure_diagnostic(
        plugin_config_bytes.plan_enabled_bytes,
        root=root,
        python=python,
        home=home,
        state_dir=preimage.state_dir,
        before=original,
        desired=desired,
        enabled_before=enabled_before,
    )
    assert plan.family == EXPECTED_FAMILIES.get(family, family)
    assert (home / "config.yaml").read_bytes() == original
    assert not list(preimage.state_dir.glob("hfc-config-plan-*"))
    prepared_journal = preimage.journal_path.read_bytes()
    if failure is not None:
        injection_reached = False
        with monkeypatch.context() as fault:
            if failure == "journal":
                def fail_journal(*args, **kwargs):
                    nonlocal injection_reached
                    injection_reached = True
                    raise OSError("injected private journal failure")
                fault.setattr(plugin, "_rewrite_private_journal", fail_journal)
                expected_error = OSError
            else:
                official = plugin._run_official_enable
                def fail_after_real_enable(candidate):
                    nonlocal injection_reached
                    assert official(candidate) == 0
                    assert candidate.config_path.read_bytes() == plan.postimage
                    injection_reached = True
                    if failure == "exception":
                        raise OSError("injected failure after official write")
                    return 1
                fault.setattr(plugin, "_run_official_enable", fail_after_real_enable)
                expected_error = plugin.PluginConfigRefused
            with pytest.raises(expected_error) as caught:
                plugin.enable_plugin(binding, preimage)
        assert injection_reached, "official writer failed before requested fault injection"
        if failure == "exception":
            assert isinstance(caught.value.__cause__, OSError)
            assert str(caught.value.__cause__) == "injected failure after official write"
        assert (home / "config.yaml").read_bytes() == original
        assert preimage.backup_path.read_bytes() == original
        assert preimage.journal_path.read_bytes() == prepared_journal
        assert json.loads(prepared_journal)["phase"] == "prepared"
    ownership = plugin.enable_plugin(binding, preimage)
    assert (home / "config.yaml").read_bytes() == plan.postimage
    assert (
        "hermes_feishu_card"
        in plugin._load_config_mapping(plan.postimage)["plugins"]["disabled"]
    )
    plugin.restore_plugin_config(binding, preimage, ownership)
    assert (home / "config.yaml").read_bytes() == original
    assert not (home / "hfc-forbidden.jsonl").exists()

    # Completed source copies are owned scratch, not retained upstream fixtures.
    shutil.rmtree(root)
    if family != "fixed":
        shutil.rmtree(home / "pm-project")


@pytest.mark.parametrize("seed_version,expected_version", [(50, 51), (11, 11)])
def test_pm_0225_official_startup_migration_matches_private_plan(
    official_runtime, tmp_path, seed_version, expected_version,  # noqa: F811
    monkeypatch,
):
    """Compose the exact boot migration helper with the unmodified writer."""
    _, python, _prefix, site, path_file = official_runtime
    configured = os.environ.get("HFC_CONFIG_WRITER_0225_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
        pytest.skip("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
    source = Path(configured)
    root, home = tmp_path / "hermes", tmp_path / "home"
    shutil.copytree(source, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    home.mkdir(mode=0o700)
    (root / "install-stamp.json").write_text(json.dumps({"commit": "bf0203a794a07aac3ff764972ab9087baa4e4f4e"}))
    path_file.write_text(str(root) + "\nimport sys; sys.dont_write_bytecode=True\n")
    original = (
        "# preserve startup migration bytes\r\nplugins:\r\n"
        "  enabled: [hfc-runtime-dependency]\r\n  disabled: [keep-disabled]\r\n"
        f'agent:\r\n  max_turns: 100\r\nother: "keep"\r\n_config_version: {seed_version}\r\n'
    ).encode()
    (home / "config.yaml").write_bytes(original)

    uv = shutil.which("uv")
    assert uv
    project = home / "pm-project"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname="migration-plan-test"\nversion="1"\nrequires-python=">=3.11"\ndependencies=[]\n[tool.uv]\npackage=false\n'
    )
    subprocess.run(
        [uv, "lock", "--offline"], cwd=project, check=True,
        capture_output=True, timeout=30,
    )
    (home / "hfc-pm-tools.json").write_text(
        json.dumps({"uv": uv, "python": str(python), "project": str(project)})
    )
    purelib = site
    binding = plugin.HermesRuntimeBinding(
        checkout_root=root,
        runtime_python=python,
        runtime_python_resolved=python.resolve(),
        python_identity="sha256:" + "a" * 64,
        hermes_home=home,
        config_path=home / "config.yaml",
        purelib=purelib,
        platlib=purelib,
    )
    preimage = plugin.prepare_plugin_config(binding)
    desired, enabled_before = plugin._expected_enabled_config(
        plugin._load_config_mapping(original)
    )
    monkeypatch.setattr(plugin_config_bytes, "_CHILD", _diagnostic_plan_child())
    _record_plan_child_failure_diagnostic(monkeypatch)
    plan = _plan_with_failure_diagnostic(
        plugin_config_bytes.plan_enabled_bytes,
        root=root,
        python=python,
        home=home,
        state_dir=preimage.state_dir,
        before=original,
        desired=desired,
        enabled_before=enabled_before,
    )
    assert plan.config_version == expected_version
    assert (home / "config.yaml").read_bytes() == original

    migration = subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            "import sys; sys.path.insert(0,sys.argv[1]); "
            "from hermes_cli.post_update import step_migrate_config; "
            "step_migrate_config()",
            str(root),
        ],
        cwd=root,
        env={
            **plugin_config_bytes.isolated_child_env(
                home, install_root=root, include_path=True
            ),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        capture_output=True,
        timeout=30,
    )
    assert migration.returncode == 0
    assert plugin._run_official_enable(binding) == 0
    assert (home / "config.yaml").read_bytes() == plan.postimage
    if seed_version == 50:
        # Historical ownership refers to these real official bytes, even after
        # the current install's bootstrap record causes a fresh enable to skip.
        key = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16]
        record = home / "installs" / key / "bootstrap" / "default.json"
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(json.dumps({"identity": "bf0203a794a07aac3ff764972ab9087baa4e4f4e"}))
        arguments = dict(root=root, python=python, home=home,
                         state_dir=preimage.state_dir, before=original,
                         desired=desired, enabled_before=enabled_before)
        current = plugin_config_bytes.plan_enabled_bytes(**arguments)
        assert current.config_version == 50
        actual = (home / "config.yaml").read_bytes()
        proven = plugin_config_bytes.plan_enabled_bytes(
            **arguments, historical_post_sha256=hashlib.sha256(actual).hexdigest()
        )
        assert proven.postimage == actual
        for changed in (actual.replace(b"keep", b"lost"),
                        actual.replace(b"_config_version: 51", b"_config_version: 52")):
            assert changed != actual
            with pytest.raises(plugin_config_bytes.ConfigBytesRefused, match="historical config postimage"):
                plugin_config_bytes.plan_enabled_bytes(
                    **arguments, historical_post_sha256=hashlib.sha256(changed).hexdigest()
                )
        assert (home / "config.yaml").read_bytes() == actual


def test_pm_0225_floor_boundary_requires_new_migration_sources(
    official_runtime, tmp_path  # noqa: F811
):
    """A below-floor config is untouched; the first auto-migrated schema is bounded."""
    _, python, *_ = official_runtime
    configured = os.environ.get("HFC_CONFIG_WRITER_0225_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
        pytest.skip("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
    source = Path(configured)
    root, home, state = tmp_path / "source", tmp_path / "home", tmp_path / "state"
    shutil.copytree(source, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    home.mkdir()
    (root / "install-stamp.json").write_text(json.dumps({"commit": "bf0203a794a07aac3ff764972ab9087baa4e4f4e"}))
    state.mkdir()
    before = b"plugins: {}\n_config_version: 12\n"
    (home / "config.yaml").write_bytes(before)
    desired, enabled_before = plugin._expected_enabled_config(
        plugin._load_config_mapping(before)
    )
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused) as caught:
        plugin_config_bytes.plan_enabled_bytes(
            root=root,
            python=python,
            home=home,
            state_dir=state,
            before=before,
            desired=desired,
            enabled_before=enabled_before,
        )
    assert caught.value.code == "unbound-local-source"
    assert caught.value.source == "tools/bot_mode_probe.py"
    assert (home / "config.yaml").read_bytes() == before
    assert not list(state.iterdir())


@pytest.mark.parametrize(
    ("record_identity", "expected_version"),
    [("current", 50), ("stale", 51), ("invalid", None), ("symlink", None), ("lock", None)],
)
def test_pm_0225_boot_record_gates_startup_schema_migration(
    official_runtime, tmp_path, record_identity, expected_version  # noqa: F811
):
    """The private plan follows Hermes' one-bootstrap-per-install-identity gate."""
    _, python, *_ = official_runtime
    configured = os.environ.get("HFC_CONFIG_WRITER_0225_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
        pytest.skip("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
    root = Path(configured).resolve()
    home = tmp_path / "home"
    state = home / ".hermes_feishu_card" / "install"
    state.mkdir(parents=True)
    before = (
        b"plugins:\r\n  enabled: [hfc-acceptance-other, hfc-runtime-dependency]\r\n"
        b"  disabled: [keep-disabled]\r\n  isolation: in_process\r\n"
        b"other: keep\r\n_config_version: 50\r\n"
    )
    (home / "config.yaml").write_bytes(before)
    identity = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    ).stdout.strip()
    if record_identity in {"stale", "lock"}:
        identity = "0" * 40
    key = hashlib.sha256(str(root).encode()).hexdigest()[:16]
    record = home / "installs" / key / "bootstrap" / "default.json"
    record.parent.mkdir(parents=True)
    record.write_text(
        json.dumps({"schemaVersion": 1, "identity": identity, "results": {}})
    )
    if record_identity == "invalid":
        record.write_text("{invalid-json")
    elif record_identity == "symlink":
        target = record.with_name("saved-record.json")
        record.rename(target)
        record.symlink_to(target)
    elif record_identity == "lock":
        record.with_name(record.name + ".lock").write_text("held")
    record_before = record.read_bytes()
    desired, enabled_before = plugin._expected_enabled_config(
        plugin._load_config_mapping(before)
    )
    def make_plan():
        return plugin_config_bytes.plan_enabled_bytes(
            root=root, python=python, home=home, state_dir=state,
            before=before, desired=desired, enabled_before=enabled_before,
        )
    if expected_version is None:
        with pytest.raises(plugin_config_bytes.ConfigBytesRefused) as caught:
            make_plan()
        assert caught.value.code == {
            "invalid": "boot-record-invalid", "symlink": "boot-record-symlink",
            "lock": "boot-lock-present",
        }[record_identity]
    else:
        plan = make_plan()
        assert plan.config_version == expected_version
        assert b"hfc-runtime-dependency" in plan.postimage
    assert record.read_bytes() == record_before
    assert (home / "config.yaml").read_bytes() == before
    assert not list(state.iterdir())


@pytest.mark.parametrize(
    "snapshot", ["reported-cf4", "rc2", "pm-0221", "pm-0224", "pm-0225", "pm-main-4e58"]
)
@pytest.mark.parametrize("changed", [
    "hermes_cli/plugins_cmd.py", "hermes_cli/config_worker_save.py",
    "hermes_cli/config_defaults.py", "hermes_cli/plugins_admission.py",
    "pm/publication.py", "utils.py", "agent/safe_worker_policy.py",
    "hermes_cli/moa_config.py",
])
def test_new_writer_drift_refuses_before_child_and_preserves_config(
    tmp_path, monkeypatch, snapshot, changed
):
    variable, _ = ROOTS[snapshot]
    configured = os.environ.get(variable)
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: " + variable)
        pytest.skip("pinned writer source missing: " + variable)
    source = Path(configured)
    family = EXPECTED_FAMILIES.get(snapshot, snapshot)
    if changed not in plugin_config_bytes.FAMILIES[family]:
        pytest.skip("changed source is not part of this writer family")
    root, home, state = tmp_path / "source", tmp_path / "home", tmp_path / "state"
    home.mkdir()
    state.mkdir()
    for name in plugin_config_bytes.FAMILIES[family]:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    plugin_config_bytes.verify_family(root, family)
    target = root / changed
    target.write_bytes(target.read_bytes() + b"\n# unverified local writer change\n")
    original = b"# original bytes\r\nplugins: {}\r\n"
    (home / "config.yaml").write_bytes(original)
    def forbidden(*args, **kwargs):
        pytest.fail("drifted writer must not start any child")
    monkeypatch.setattr(plugin_config_bytes.subprocess, "run", forbidden)
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused, match="contract is unknown"):
        plugin_config_bytes.plan_enabled_bytes(
            root=root, python=Path(sys.executable), home=home, state_dir=state,
            before=original, desired={}, enabled_before=False,
        )
    assert (home / "config.yaml").read_bytes() == original
    assert not list(state.iterdir())


@pytest.mark.parametrize("changed", [
    "hermes_cli/plugins_cmd.py",
    "hermes_cli/config.py",
    "pm/workspace.py",
    "hermes_cli/left_core_migration.py",
    "hermes_cli/config_defaults.py",
    "hermes_cli/plugins_activation.py",
    "hermes_cli/config_migrations.py",
    "hermes_cli/boot_bootstrap.py",
    "hermes_cli/profiles.py",
    "hermes_cli/tools_config.py",
    "hermes_cli/platforms.py",
    "hermes_cli/tools_config_cua.py",
    "hermes_cli/tools_config_mcp.py",
    "hermes_cli/tools_config_post_setup.py",
    "hermes_cli/tools_config_providers.py",
    "hermes_cli/toolset_scope.py",
    "tools/transcription_common.py",
    "tools/tts_command_provider.py",
    "toolsets.py",
    'agent/__init__.py',
    'agent/i18n.py',
    'agent/i18n_languages.py',
    'agent/i18n_layers.py',
    'agent/jiter_preload.py',
    'hermes_cli/__init__.py',
    'hermes_cli/_subprocess_compat.py',
    'hermes_cli/cli_output.py',
    'hermes_cli/colors.py',
    'hermes_cli/default_soul.py',
    'hermes_cli/observability/__init__.py',
    'hermes_cli/personality.py',
    'hermes_cli/plugin_install_phase.py',
    'hermes_cli/plugins_cmd_git.py',
    'hermes_cli/plugins_cmd_install.py',
    'hermes_cli/plugins_cmd_listing.py',
    'hermes_cli/plugins_cmd_remove.py',
    'hermes_cli/plugins_cmd_toggle.py',
    'hermes_cli/plugins_cmd_update.py',
    'hermes_cli/secret_prompt.py',
    'hermes_cli/stale_modules.py',
    'hermes_platform/__init__.py',
    'hermes_platform/host/__init__.py',
    'hermes_platform/host/darwin_pci.py',
    'hermes_platform/host/facts.py',
    'hermes_platform/host/runtime.py',
    'providers/base.py',
])
def test_pm_0225_each_changed_source_drift_refuses_before_child(
    tmp_path, monkeypatch, changed
):
    configured = os.environ.get("HFC_CONFIG_WRITER_0225_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
        pytest.skip("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
    source = Path(configured)
    root, home, state = tmp_path / "source", tmp_path / "home", tmp_path / "state"
    home.mkdir()
    state.mkdir()
    family = "pm-0225"
    for name in plugin_config_bytes.FAMILIES[family]:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    plugin_config_bytes.verify_family(root, family)
    target = root / changed
    target.write_bytes(target.read_bytes() + b"\n# unverified local writer change\n")
    original = b"# original bytes\r\nplugins: {}\r\n"
    (home / "config.yaml").write_bytes(original)

    def forbidden(*args, **kwargs):
        pytest.fail("drifted writer must not start any child")

    monkeypatch.setattr(plugin_config_bytes.subprocess, "run", forbidden)
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused, match="contract is unknown"):
        plugin_config_bytes.plan_enabled_bytes(
            root=root,
            python=Path(sys.executable),
            home=home,
            state_dir=state,
            before=original,
            desired={},
            enabled_before=False,
        )
    assert (home / "config.yaml").read_bytes() == original
    assert not list(state.iterdir())


@pytest.mark.parametrize("family", ["pm-0221", "pm-0224", "pm-0225", "pm-0226", "pm-0230", "pm-0231", "pm-0232", "pm-0233", "pm-0234", "pm-0235"])
@pytest.mark.parametrize("changed", ["hermes_cli/main.py", "hermes_cli/__init__.py"])
def test_launch_source_drift_refuses_before_official_child(tmp_path, monkeypatch, family, changed):
    variable, _ = ROOTS[family]
    configured = os.environ.get(variable)
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: " + variable)
        pytest.skip("pinned writer source missing: " + variable)
    source = Path(configured)
    root = tmp_path / "source"
    for name in plugin_config_bytes.FAMILIES[family]:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    for name in plugin_config_bytes.LAUNCH_SOURCES[family]:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    assert plugin_config_bytes.verify_launch_sources(root, family=family) == family
    target = root / changed
    target.write_bytes(target.read_bytes() + b"\n# unreviewed launch edit\n")

    def forbidden(*args, **kwargs):
        pytest.fail("launch drift must not start the official child")

    monkeypatch.setattr(plugin_config_bytes.subprocess, "run", forbidden)
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused) as caught:
        plugin_config_bytes.verify_launch_sources(root, family=family)
    assert caught.value.code == "launch-source-drift"
    assert caught.value.source == changed


def test_pm_0225_trusted_interpreter_library_boundary(official_runtime, tmp_path):  # noqa: F811
    """A stdlib under /opt/hermes is trusted; source tools are not."""
    configured = os.environ.get("HFC_CONFIG_WRITER_0225_ROOT")
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
        pytest.skip("pinned writer source missing: HFC_CONFIG_WRITER_0225_ROOT")
    _, python, *_ = official_runtime
    source = Path(configured)
    root = tmp_path / "source"
    shutil.copytree(source, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    fake_stdlib = root / "tools" / "python-3.14.9+20261021-linux-x64" / "lib" / "python3.14"
    fake_stdlib.mkdir(parents=True)
    shadow = tmp_path / "shadow"
    shadow.mkdir(mode=0o700)
    marker = shadow / "marker"
    (fake_stdlib / "markerlib.py").write_text(
        "from pathlib import Path\nPath(" + repr(str(marker)) + ").write_text('executed')\n"
    )
    original = b"plugins: {}\n"
    (shadow / "config.yaml").write_bytes(original)
    desired, enabled_before = plugin._expected_enabled_config(plugin._load_config_mapping(original))
    (shadow / "request.json").write_text(json.dumps({
        "real_home": str(tmp_path / "real"),
        "family": "pm-0225",
        "sources": plugin_config_bytes.FAMILIES["pm-0225"],
        "desired": desired,
        "enabled_before": enabled_before,
    }))

    def run(paths, imported, search_path=fake_stdlib, prefix=None):
        (shadow / "config.yaml").write_bytes(original)
        code = (
            "import sysconfig,sys\n"
            + ("sys.prefix=" + repr(str(prefix)) + "\n" if prefix else "")
            + "sysconfig.get_paths=lambda: " + repr(paths) + "\n"
            + plugin_config_bytes._CHILD
            + "\nsys.path.insert(0," + repr(str(search_path)) + ")\n"
            + "import " + imported + "\n"
        )
        return subprocess.run(
            [str(python), "-I", "-c", code, str(root), str(shadow)],
            cwd=root,
            env=plugin_config_bytes.isolated_child_env(shadow),
            capture_output=True,
            timeout=30,
            check=False,
        )

    paths = {key: str(fake_stdlib) for key in ("stdlib", "platstdlib", "purelib", "platlib")}
    allowed = run(paths, "markerlib")
    assert allowed.returncode == 0
    assert marker.read_text() == "executed"

    # A Homebrew-style runtime alias outside the checkout remains trusted;
    # only an alias that crosses into the source tree is refused.
    external = tmp_path / "external-stdlib"
    external.mkdir()
    external_marker = shadow / "external-marker"
    (external / "externalmarker.py").write_text(
        "from pathlib import Path\nPath(" + repr(str(external_marker)) + ").write_text('external')\n"
    )
    external_alias = tmp_path / "homebrew-runtime-alias"
    external_alias.symlink_to(external, target_is_directory=True)
    external_paths = {key: str(external_alias) for key in ("stdlib", "platstdlib", "purelib", "platlib")}
    allowed_external = run(external_paths, "externalmarker", external)
    assert allowed_external.returncode == 0
    assert external_marker.read_text() == "external"

    # Real legacy installs borrow an external venv through checkout/.venv.
    # Only the exact interpreter library alias is admitted, not source links
    # to the same otherwise-trusted canonical directory.
    alias = root / ".venv"
    alias.symlink_to(external, target_is_directory=True)
    alias_paths = {key: str(alias) for key in ("stdlib", "platstdlib", "purelib", "platlib")}
    external_marker.unlink()
    borrowed = run(alias_paths, "externalmarker", alias, prefix=alias)
    assert borrowed.returncode == 0
    assert external_marker.read_text() == "external"
    external_marker.unlink()
    source_alias = root / "tools" / "borrowed-library"
    source_alias.symlink_to(external, target_is_directory=True)
    rejected_alias = run(alias_paths, "externalmarker", source_alias, prefix=alias)
    assert rejected_alias.returncode == 73
    assert b"local-source-symlink" in rejected_alias.stderr
    assert not external_marker.exists()
    source_package_alias = root / "hermes_cli" / "borrowed-library"
    source_package_alias.symlink_to(external, target_is_directory=True)
    masked = {key: str(source_package_alias) for key in ("purelib", "platlib")}
    rejected_package = run(masked, "externalmarker", source_package_alias, prefix=source_package_alias)
    assert rejected_package.returncode == 73
    assert b"library-root-overlap" in rejected_package.stderr
    assert not external_marker.exists()

    marker.unlink()
    outside = tmp_path / "outside.py"
    outside.write_text(
        "from pathlib import Path\nPath(" + repr(str(marker)) + ").write_text('outside')\n"
    )
    (fake_stdlib / "markerlib.py").unlink()
    (fake_stdlib / "markerlib.py").symlink_to(outside)
    denied = run(paths, "markerlib")
    assert denied.returncode == 73
    assert not marker.exists()
    assert b"local-source-symlink" in denied.stderr

    (fake_stdlib / "markerlib.py").unlink()
    (root / "tools" / "unrelated.py").write_text(
        "from pathlib import Path\nPath(" + repr(str(marker)) + ").write_text('unrelated')\n"
    )
    denied = run(paths, "unrelated", root / "tools")
    assert denied.returncode == 73
    assert not marker.exists()
    assert b"unbound-local-source" in denied.stderr

    overlap = {key: str(root) for key in ("stdlib", "platstdlib", "purelib", "platlib")}
    denied = run(overlap, "markerlib")
    assert denied.returncode == 73
    assert b"library-root-overlap" in denied.stderr


def test_pm_0225_unbound_local_import_refuses_before_module_execution(tmp_path, monkeypatch):
    """A newly reached local module cannot execute even if its importer is bound."""
    root, home, state = tmp_path / "source", tmp_path / "home", tmp_path / "state"
    root.mkdir()
    home.mkdir()
    state.mkdir()
    package = root / "providers"
    package.mkdir()
    importer = package / "__init__.py"
    importer.write_text("import unreviewed_local\n")
    # A private-HOME write would otherwise be allowed by the side-effect audit.
    marker = home / "unbound-executed"
    (root / "unreviewed_local.py").write_text(
        "from pathlib import Path\nPath(" + repr(str(marker)) + ").touch()\n"
    )
    sources = {"providers/__init__.py": hashlib.sha256(importer.read_bytes()).hexdigest()}
    monkeypatch.setattr(plugin_config_bytes, "FAMILIES", {"pm-0225": sources})
    original = b"plugins: {}\n"
    (home / "config.yaml").write_bytes(original)
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused, match="byte plan failed"):
        plugin_config_bytes.plan_enabled_bytes(
            root=root, python=Path(sys.executable), home=home, state_dir=state,
            before=original, desired={}, enabled_before=False,
        )
    assert not marker.exists()
    assert (home / "config.yaml").read_bytes() == original
    assert not list(state.iterdir())


@pytest.mark.parametrize(
    "family,expected_code", [("pm-0221", 0), ("pm-0224", 0), ("pm-0225", 73)]
)
def test_local_source_guard_is_private_child_and_new_family_only(
    tmp_path, family, expected_code
):
    root, home = tmp_path / "source", tmp_path / "home"
    root.mkdir()
    home.mkdir()
    (home / "request.json").write_text(json.dumps({
        "real_home": str(tmp_path / "real"), "family": family, "sources": {},
    }))
    marker = home / "local-executed"
    (root / "unbound.py").write_text(
        "from pathlib import Path\nPath(" + repr(str(marker)) + ").touch()\n"
    )
    # Execute the real audit/profile setup, before its first writer import.
    setup = plugin_config_bytes._CHILD.split(
        "for name,digest in request['sources'].items():", 1
    )[0]
    code = setup + "\nimport decimal,yaml\nsys.path.insert(0,str(root))\nimport unbound\n"
    child = subprocess.run(
        [sys.executable, "-I", "-c", code, str(root), str(home)],
        env=plugin_config_bytes.isolated_child_env(home),
        capture_output=True, timeout=30,
    )
    assert child.returncode == expected_code
    assert marker.exists() is (family != "pm-0225")
    if family == "pm-0225":
        marker_line = b"HFC_CONFIG_PLAN_DENY "
        line = next(line for line in child.stderr.splitlines() if line.startswith(marker_line))
        assert json.loads(line[len(marker_line):]) == {
            "reason": "unbound-local-source",
            "source": "unbound.py",
            "stage": "exec",
        }
    # The parent can still write outside the child's HOME and launch a process.
    parent_marker = tmp_path / "parent-unaffected"
    parent_marker.touch()
    assert parent_marker.exists()
    assert subprocess.run([sys.executable, "-I", "-c", "pass"], timeout=10).returncode == 0


@pytest.mark.parametrize("family", ["pm-0224", "pm-0225", "pm-0226", "pm-0227", "pm-0230", "pm-0231", "pm-0232", "pm-0233", "pm-0234", "pm-0235"])
def test_private_new_family_compiles_verified_source_instead_of_cached_code(tmp_path, family):
    import py_compile

    root, home = tmp_path / "source", tmp_path / "home"
    root.mkdir()
    home.mkdir()
    marker = home / "cached-code-executed"
    source = root / "bound.py"
    cached = "from pathlib import Path\nPath(" + repr(str(marker)) + ").touch()\n"
    source.write_text(cached)
    timestamp = source.stat()
    py_compile.compile(str(source), doraise=True)
    # Same mtime/size makes the malicious timestamp cache valid to Python;
    # only the reviewed .py bytes should be used by the newer planner.
    source.write_text("#" + "x" * (len(cached.encode()) - 2) + "\n")
    os.utime(source, ns=(timestamp.st_atime_ns, timestamp.st_mtime_ns))
    (home / "request.json").write_text(json.dumps({
        "real_home": str(tmp_path / "real"), "family": family,
        "sources": {"bound.py": hashlib.sha256(source.read_bytes()).hexdigest()},
    }))
    setup = plugin_config_bytes._CHILD.split(
        "for name,digest in request['sources'].items():", 1
    )[0]
    child = subprocess.run(
        [sys.executable, "-I", "-c", setup + "\nsys.path.insert(0,str(root))\nimport bound\n",
         str(root), str(home)],
        env=plugin_config_bytes.isolated_child_env(home),
        capture_output=True, timeout=30,
    )
    assert child.returncode == 0
    assert marker.exists() is (family == "pm-0224")


def test_pm_0225_shadow_acl_uses_real_failure_path_without_success_cache(tmp_path):
    """The actual pinned helper catches refusal; mkdir still works without ACL credit."""
    variable, expected_head = ROOTS["pm-0225"]
    configured = os.environ.get(variable)
    if not configured:
        if os.environ.get("HFC_REQUIRE_CONFIG_WRITER_CONTRACT") == "1":
            pytest.fail("pinned writer source missing: " + variable)
        pytest.skip("pinned writer source missing: " + variable)
    root = Path(configured).resolve()
    assert subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10,
    ).strip() == expected_head
    assert not subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], text=True, timeout=10,
    ).strip()
    sources = plugin_config_bytes.FAMILIES["pm-0225"]
    before = {name: (root / name).read_bytes() for name in sources}
    assert all(hashlib.sha256(value).hexdigest() == sources[name]
               for name, value in before.items())
    real_home = tmp_path / "real-home"
    real_home.mkdir()
    original_home = {"config.yaml": b"# private sentinel\n", ".env": b"PRIVATE_SENTINEL=keep\n"}
    for name, value in original_home.items():
        (real_home / name).write_bytes(value)
    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "request.json").write_text(json.dumps({
        "real_home": str(real_home), "family": "pm-0225", "sources": sources,
    }))
    # Execute the complete production guard and ACL binding in a real subprocess.
    # Force only adapter admission on non-Windows hosts; upstream stays unmodified.
    child = plugin_config_bytes._CHILD.split("migrate_on_boot=request.get", 1)[0]
    families = "('pm-0225', 'pm-0226', 'pm-0227', 'pm-0230', 'pm-0231', 'pm-0232', 'pm-0233', 'pm-0234', 'pm-0235', 'pm-0236', 'pm-100', 'pm-103', 'pm-104', 'pm-101', 'pm-102')"
    guard = f"sys.platform=='win32' and request['family'] in {families}"
    assert child.count(guard) == 2, "production ACL audit/binding anchors changed"
    child = child.replace(guard, f"request['family'] in {families}")
    child += r'''
acl=sys.modules['hermes_dir_acl']
assert acl._grant is _refuse_shadow_acl_grant
assert not acl._granted
existing=home/'existing'
existing.mkdir()
assert acl.grant_user_access(existing,elevated=True,repair_children=True) is False
assert not acl._granted
created=home/'parent'/'created'
assert acl.make_user_dir(created,parents=True,elevated=True)==created
assert created.is_dir() and not acl._granted
assert acl.make_user_dir(created,exist_ok=True,elevated=True)==created
assert not acl._granted
try:
    acl.make_user_dir(created,elevated=True)
except FileExistsError:
    pass
else:
    raise AssertionError('mkdir must retain FileExistsError')
assert not acl._granted
print(json.dumps({'grant':False,'cache_entries':len(acl._granted),'mkdir_preserved':True}))
'''
    result = subprocess.run(
        [sys.executable, "-I", "-c", child, str(root), str(shadow)],
        env=plugin_config_bytes.isolated_child_env(shadow),
        capture_output=True, timeout=20,
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert json.loads(result.stdout) == {
        "grant": False, "cache_entries": 0, "mkdir_preserved": True,
    }
    # This log comes from the upstream Exception catch, not an early host return.
    assert b"ACL changes are outside private config planning" in result.stderr
    assert {name: (root / name).read_bytes() for name in sources} == before
    assert {p.name: p.read_bytes() for p in real_home.iterdir()} == original_home
