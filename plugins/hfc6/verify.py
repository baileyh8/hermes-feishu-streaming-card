"""Run the HFC 6 plug-in swap in disposable homes, entirely on loopback."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from build import DISPLAY_PIN, HERE, PIN, ROOT, UPSTREAM, VERSION, build, upstream_files
from build import V5 as DISPLAY_SOURCE

STOCK, HFC, V5 = "feishu", "hfc-feishu", "hermes-feishu-card"


def interpreter() -> Path:
    candidates = set()
    for path in (Path.home() / ".hermes/installs").glob("*/facts.json"):
        facts = json.loads(path.read_text(encoding="utf-8"))
        root = facts.get("packages", {}).get("venv", {}).get("environment")
        if root and (Path(root) / "bin/python").is_file():
            candidates.add(Path(root) / "bin/python")
    if len(candidates) != 1:
        raise SystemExit("请用 --python 指定含 Hermes 和 lark-oapi 依赖的 Python 解释器。")
    return candidates.pop()  # Do not resolve the venv symlink.


def resolve_commit(source: Path, requested: str | None) -> str:
    """Pin the selected checkout once for an offline, reproducible run."""
    if requested is not None and not re.fullmatch(r"[0-9a-f]{40}", requested):
        raise ValueError("--hermes-commit requires a full Git commit id")
    rev = (requested or "HEAD") + "^{commit}"
    commit = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(source), "rev-parse", "--verify", rev],
        check=True, capture_output=True, text=True, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    ).stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or (requested and requested != commit):
        raise ValueError("Unexpected Hermes Git revision")
    return commit


def snapshot(source: Path, dest: Path, commit: str) -> None:
    # Filter the root tree before archive: git may otherwise prefetch even
    # excluded blobs in sparse clones. Write the derived tree only in the lab.
    cmd = ["git", "--no-replace-objects", "-C", str(source)]
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
    objects = subprocess.check_output(
        [*cmd, "rev-parse", "--path-format=absolute", "--git-path", "objects"], env=env, text=True,
    ).rstrip("\n")
    entries = subprocess.check_output([*cmd, "ls-tree", "-z", commit], env=env).split(b"\0")
    keep = b"".join(row + b"\0" for row in entries if row and
                    row.partition(b"\t")[2] not in {b"apps", b"tests", b"contributors"})
    with tempfile.TemporaryDirectory(dir=dest.parent) as store, tempfile.TemporaryFile(dir=dest.parent) as archive:
        env.update(GIT_OBJECT_DIRECTORY=store, GIT_ALTERNATE_OBJECT_DIRECTORIES=json.dumps(objects, ensure_ascii=False))
        tree = subprocess.check_output([*cmd, "mktree", "-z"], env=env, input=keep).decode("ascii").strip()
        subprocess.run([*cmd, "archive", "--format=tar", tree], check=True, stdout=archive, env=env)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as tar:
            tar.extractall(dest, filter="data")


def tree_digest(root: Path) -> str:
    data = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or path.is_file():
            name = path.relative_to(root).as_posix().encode()
            content = (b"L" + os.readlink(path).encode() if path.is_symlink()
                       else b"F" + path.read_bytes())
            data.update(name + b"\0" + hashlib.sha256(content).digest())
    return data.hexdigest()


def bundle(folder: Path) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                info = zipfile.ZipInfo(path.relative_to(folder.parent).as_posix())
                info.external_attr = 0o100644 << 16
                archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def config(enabled: list[str], disabled: list[str]) -> str:
    return f"plugins:\n  enabled: {json.dumps(enabled)}\n  disabled: {json.dumps(disabled)}\n"


def activity_config(single_line: bool = False, *, mist: bool = False) -> str:
    # The Feishu catalog plugin is installed (but disabled) in this profile.
    # Model a subsequent start: initial installation notices are exercised
    # separately by gateway-test and must not count as a tool update.
    return config([HFC], [STOCK, V5]) + f"""  stream_reasoning_deltas: true
  entries:
    hfc-feishu:
      settings:
        card:
          layout: {"mist" if mist else "single_line" if single_line else "task"}
          show_reasoning: true
          tool_activity: full
_left_core_installed: [feishu]
display:
  platforms:
    feishu:
      tool_progress: "off"
      show_reasoning: false
"""


def run_lab(args: argparse.Namespace, root: Path) -> dict[str, object]:
    state = root / "state"
    plugins = state / "plugins"
    core = root / "hermes"
    for folder in (root / "home", root / "tmp", plugins):
        folder.mkdir(parents=True, mode=0o700)
    (root / ".lab").touch()
    python = (args.python or interpreter()).absolute()
    layout = "mist" if args.mist else "single_line" if args.single_line else "task"

    def run(cmd: list[str], cwd: Path, stage: str) -> subprocess.CompletedProcess[str]:
        lab = root if cwd == HERE else cwd
        env = {"HOME": str(lab / "home"), "HERMES_HOME": str(lab / "state"),
               "TMPDIR": str(lab / "tmp"), "LANG": "en_US.UTF-8", "PATH": os.defpath}
        if args.compat_version:
            # Exercise the real installed entry point, never start a V5 sidecar.
            env.update(HFC_LAB_V5="1", HFC_LAB_COMPAT_VERSION=args.compat_version,
                       HERMES_FEISHU_CARD_ENABLED="0")
        if layout != "task":
            env["HFC_LAB_SINGLE_LINE"] = "1"
        if args.mist:
            env["HFC_LAB_MIST"] = "1"
        # A timed-out harness must not leave a gateway child running afterwards.
        with subprocess.Popen(cmd, cwd=cwd, env=env, text=True, start_new_session=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            try:
                out, err = child.communicate(timeout=180)
            except BaseException:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.communicate()
                raise
        result = subprocess.CompletedProcess(cmd, child.returncode, out, err)
        if result.returncode:
            # Only synthetic identifiers are used by the isolated child.
            # The long JSON list of executed tests on stdout must not hide
            # unittest's traceback on stderr.
            tail = (result.stderr[-2400:] + result.stdout[-480:]).replace(str(root), "<lab>")
            raise SystemExit(f"{stage} 验证失败 (exit {result.returncode})\n{tail}")
        return result

    units = run([sys.executable, "-BS", "-m", "unittest", "discover", "-v", "-s", "tests"], HERE, "unit")
    count = re.search(r"Ran (\d+) tests?", units.stderr)
    unit_names = re.findall(r"^(test_\w+) \(", units.stderr, re.MULTILINE)
    if (not count or not unit_names or len(unit_names) != int(count[1])
            or "OK" not in units.stderr or "skipped" in units.stderr):
        raise SystemExit("没有完整执行本地单元测试。")
    commit = resolve_commit(args.hermes, args.hermes_commit)
    snapshot(args.hermes, core, commit)
    before = tree_digest(core)
    original = upstream_files(args.feishu)
    for name, data in original.items():
        file = plugins / STOCK / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    phases = []
    keys = set()
    settings = state / "config.yaml"
    initial = config([STOCK, V5], []) if args.compat_version else config([STOCK], [V5, HFC])
    active = config([HFC], [V5, STOCK])
    if layout != "task":
        active += f"  entries:\n    hfc-feishu:\n      settings:\n        card:\n          layout: {layout}\n"

    def phase(name: str, cfg: str) -> None:
        print(f"  {name}", file=sys.stderr, flush=True)
        settings.write_text(cfg, encoding="utf-8")
        result = run([str(python), "-BIS", str(HERE / "lab/worker.py"), str(core), name], root, name)
        row = json.loads(result.stdout.splitlines()[-1])
        if row["mode"] != name or not row["ok"] or not row["tests"]:
            raise SystemExit("阶段未通过 " + name)
        keys.add(row.pop("session_digest"))
        phases.append(row)

    phase("baseline", initial)
    built = root / HFC
    build(args.feishu, built)
    artifact = bundle(built)
    # Test the exact archive which will be returned, not the input sources.
    with zipfile.ZipFile(io.BytesIO(artifact)) as archive:
        archive.extractall(plugins)
    deployed = tree_digest(plugins / HFC)
    if deployed != tree_digest(built):
        raise SystemExit("压缩包和构建目录不同。")
    phase("conflict", config([STOCK, V5, HFC], []) if args.compat_version else config([STOCK, HFC], [V5]))
    phase("enhanced", active)
    phase("restart", active)
    phase("rollback", initial)
    if tree_digest(plugins / HFC) != deployed:
        raise SystemExit("运行时修改了插件。")
    (plugins / HFC).rename(root / "removed")
    phase("uninstalled", initial)
    extended: dict[str, object] = {}
    if args.extended:
        def trial(kind: str, stage: str = "enhanced") -> dict[str, object]:
            print(f"  {kind} / {stage}", file=sys.stderr, flush=True)
            lab = root / (f"{kind}-{stage}" if kind == "control-test" else kind)
            target = lab / "state" / "plugins"
            if not lab.exists():
                for folder in (lab / "home", lab / "tmp", target):
                    folder.mkdir(parents=True, mode=0o700)
                (lab / ".lab").touch()
                shutil.copytree(plugins / STOCK, target / STOCK)
            if stage == "enhanced":
                with zipfile.ZipFile(io.BytesIO(artifact)) as archive:
                    archive.extractall(target)
            cfg = active if stage == "enhanced" else initial
            if kind in ("activity-test", "approval-activity"):
                cfg = activity_config(args.single_line, mist=args.mist)
            cfg_path = lab / "state" / "config.yaml"
            cfg_path.write_text(cfg, encoding="utf-8")
            res = run([str(python), "-BIS", str(HERE / "lab/worker.py"), str(core), stage, kind],
                      lab, kind + "/" + stage)
            if (cfg_path.read_text(encoding="utf-8") != cfg or upstream_files(target / STOCK) != original
                    or stage != "baseline" and tree_digest(target / HFC) != deployed):
                raise SystemExit(f"{kind} 配置或插件校验不一致。")
            value = json.loads(res.stdout.splitlines()[-1])
            return {"scenarios": value} if isinstance(value, list) else dict(value)

        switched = [trial("gateway-test", stage) for stage in ("baseline", "enhanced", "rollback")]
        if ([r["earlier_answers_in_context"] for r in switched] != [0, 1, 4]
                or [r["phase"] for r in switched] != ["baseline", "enhanced", "rollback"]):
            raise SystemExit("切换后没有保留官方会话。")
        extended["gateway_switch"] = switched
        extended["compatibility"] = [trial("control-test", stage) for stage in ("baseline", "enhanced")]
        extended["nostream"] = trial("nostream-test")
        for kind in ("activity-test", "approval-activity", "wire-test", "crash-test",
                     "stream-before", "stream-crash", "stream-patch"):
            extended[kind] = trial(kind)

    if (settings.read_text(encoding="utf-8") != initial or len(keys) != 1
            or tree_digest(core) != before or upstream_files(args.feishu) != original
            or upstream_files(plugins / STOCK) != original):
        raise SystemExit("配置、会话键、Hermes 快照或官方插件与预期不一致。")

    if args.bundle_out:
        with args.bundle_out.open("xb") as target:
            target.write(artifact)
    return {"result": "pass", "version": VERSION, "hermes_commit": commit,
            "layout": layout,
            "hermes_snapshot_sha256": before, "snapshot_unchanged": True,
            "feishu_catalog_revision": UPSTREAM, "feishu_runtime_sha256": PIN,
            "v5_display_commit": DISPLAY_SOURCE, "v5_display_sha256": DISPLAY_PIN,
            "official_unchanged": True, "restored_config": True, "same_session_key": True,
            "archive_sha256": hashlib.sha256(artifact).hexdigest(), "unit_tests": len(unit_names),
            "unit_checks": unit_names, "distinct_integration_checks": len(
                {check for row in phases for check in row["checks"]}),
            "phases": phases, "integration_runs": sum(row["tests"] for row in phases),
            "extended": extended, "extended_run": args.extended,
            "compatibility_wheel": args.compat_version, "v5_sidecar_started": False,
            "transport": "Feishu SDK to 127.0.0.1 only", "live_feishu": False, "live_model": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hermes", type=Path, default=Path.home() / ".hermes/hermes-agent")
    parser.add_argument("--hermes-commit", help="full commit id to test (default: selected checkout HEAD)")
    parser.add_argument("--feishu", type=Path, default=Path.home() / ".hermes/plugins/feishu")
    parser.add_argument("--python", type=Path, help="Hermes venv interpreter")
    parser.add_argument("--bundle-out", type=Path, help="write verified zip to a new file")
    parser.add_argument("--extended", action="store_true",
                        help="run the real gateway, offline model, app-lock and writer crash scenarios")
    layouts = parser.add_mutually_exclusive_group()
    layouts.add_argument("--single-line", action="store_true", help="exercise the single-line status layout")
    layouts.add_argument("--mist", action="store_true", help="exercise the mist single-line layout")
    compat = parser.add_mutually_exclusive_group()
    compat.add_argument("--with-v5", action="store_const", dest="compat_version", const="5.0.29",
                        help="check the installed V5.0.29 entry in stock phases, sidecar off")
    compat.add_argument("--with-compat", action="store_const", dest="compat_version", const=VERSION,
                        help="check the matching compatibility wheel in stock phases, sidecar off")
    args = parser.parse_args()
    if os.name != "posix" or sys.flags.optimize:
        raise SystemExit("技术验证需要 POSIX 环境和未关闭的 Python 断言。")
    if sys.version_info < (3, 12):
        raise SystemExit("验证脚本需要 Python 3.12 或更高版本。")
    base = ROOT / ".codex/hfc-tmp"
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    ignore = base / ".gitignore"
    if not ignore.exists():
        with ignore.open("x", encoding="utf-8") as file:
            file.write("*\n")
    with tempfile.TemporaryDirectory(dir=base, prefix="hfc6-lab.") as path:
        report = run_lab(args, Path(path))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
