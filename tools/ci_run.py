"""Run bounded pytest processes in separate Git clones and private state.

CI provides immutable read-only upstream fixtures. Worker clones avoid racing
wheel builds, package metadata or source mutation; each process gets its own
HOME, state, TMPDIR and basetemp. No additional parallel-test dependency is used.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.preflight import child_environment, cleanup_scratch

ROOT = Path(__file__).resolve().parents[1]
FORWARD = {
    "HFC_TEST_WHEEL", "HFC_LEGACY_PLUGIN_PYTHON", "HFC_LEGACY_PLUGIN_SOURCE_ROOT",
    "HFC_REQUIRE_LEGACY_PLUGIN_INSTALL", "HFC_REQUIRE_CONFIG_WRITER_CONTRACT",
    "HFC_REQUIRE_UPSTREAM_RATE_CONTRACT", "HFC_REQUIRE_BACKGROUND_COHORTS", "HFC_UPSTREAM_PM_ROOT",
    "HFC_CONFIG_WRITER_PM_MAIN_ROOT", "HFC_CONFIG_WRITER_CF4_ROOT",
    "HFC_CONFIG_WRITER_RC2_ROOT", "HFC_CONFIG_WRITER_0221_ROOT", "HFC_CONFIG_WRITER_0224_ROOT",
    "HFC_CONFIG_WRITER_0225_ROOT", "HFC_CONFIG_WRITER_0226_ROOT", "HFC_CONFIG_WRITER_0227_ROOT",
    "HFC_CONFIG_WRITER_0230_ROOT", "HFC_CONFIG_WRITER_0231_ROOT",
    "HFC_CONFIG_WRITER_0232_ROOT", "HFC_CONFIG_WRITER_0233_ROOT", "HFC_CONFIG_WRITER_0234_ROOT",
    "HFC_CONFIG_WRITER_0235_ROOT",
    "HFC_UPSTREAM_0230_ROOT", "HFC_UPSTREAM_0231_ROOT", "HFC_UPSTREAM_0232_ROOT",
    "HFC_UPSTREAM_0233_ROOT", "HFC_UPSTREAM_0234_ROOT", "HFC_UPSTREAM_0235_ROOT",
    "HFC_REQUIRE_0230_PIN",
    "HFC_REQUIRE_0231_PIN", "HFC_REQUIRE_0232_PIN", "HFC_REQUIRE_0233_PIN", "HFC_REQUIRE_0234_PIN",
    "HFC_REQUIRE_0235_PIN",
    "HFC_REQUIRE_0226_PIN", "HFC_REQUIRE_PM_ROOT_ENTRYPOINT",
    "HFC_CONFIG_WRITER_MAIN_4E58_ROOT", "HFC_REQUIRE_PM_GENERATION", "HFC_REQUIRE_PM_REBIND",
    "HFC_REQUIRE_ISSUE471_PIN",
}


def prepare_private_runtime(env, private, output):
    """Create a new prefix; never copy launchers or modify the borrowed venv."""
    if not env.get("HFC_LEGACY_PLUGIN_PYTHON"):
        return False
    wheel = env.get("HFC_TEST_WHEEL")
    if not wheel or not Path(wheel).is_file():
        raise ValueError("ordinary wheel required for private official runtime")
    runtime = private / "official-runtime"
    subprocess.run([
        env["HFC_LEGACY_PLUGIN_PYTHON"], "-I", "-B", "-m", "venv", "--without-pip",
        "--system-site-packages", str(runtime),
    ], check=True, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=60)
    python = runtime / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([
        sys.executable, "-I", "-B", "-m", "pip", "--python", str(python), "install",
        "--no-index", "--no-deps", "--force-reinstall", wheel,
    ], check=True, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=90)
    prefix, site = json.loads(subprocess.check_output([
        str(python), "-I", "-B", "-c",
        "import json,sys,sysconfig;print(json.dumps([sys.prefix,sysconfig.get_paths()['purelib']]))",
    ], env=env, text=True, timeout=20))
    if Path(prefix).resolve() != runtime.resolve() or runtime.resolve() not in Path(site).resolve().parents:
        raise ValueError("private ordinary runtime prefix mismatch")
    env["HFC_LEGACY_PLUGIN_PYTHON"] = str(python)
    # This internal flag is deliberately absent from FORWARD. Every successful
    # worker follows the same split; provisioning failure never falls back to
    # a shared runtime or a different collection partition.
    env["HFC_CI_PRIVATE_OFFICIAL_RUNTIME"] = "1"
    return True


def run_worker(index, args, targets, fixture):
    private = Path(tempfile.mkdtemp(prefix="hfc-ci-", dir=args.scratch)).resolve()
    original = private.stat()
    for name in ("home", "state", "pytest", "tmp"):
        (private / name).mkdir(mode=0o700)
    source = private / "source"
    # The checked-out commit is the authority, including synthetic PR merges.
    subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", str(ROOT), str(source)], check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    subprocess.run(["git", "checkout", "--quiet", "--detach", commit], cwd=source, check=True)
    env = child_environment(os.environ, private, fixture)
    for name, value in os.environ.items():
        if name in FORWARD or name.startswith("HFC_UPSTREAM_") and name.endswith("_ROOT"):
            env[name] = value
    env.update(TMPDIR=str(private / "tmp"), TEMP=str(private / "tmp"), TMP=str(private / "tmp"))
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_PLUGINS", None)
    stem = f"{args.group}-{index}"
    log = args.results / f"{stem}.log"
    command = [
        sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tools.ci_shard",
        "--hfc-shard-index", str(index), "--hfc-shard-count", str(args.shards),
        "--hfc-shard-profile", args.profile,
        "--hfc-shard-report", str(args.results / f"{stem}.json"),
        "--hfc-progress-report", str(args.results / f"{stem}.progress"),
        "--basetemp", str(private / "pytest"), "--junitxml", str(args.results / f"{stem}.xml"),
        "--durations=20", "--durations-min=1.0", *targets,
    ]
    started = time.monotonic()
    with log.open("w") as output:
        try:
            runtime_isolated = prepare_private_runtime(env, private, output)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            output.write(f"private ordinary-wheel runtime preparation failed: {type(exc).__name__}\n")
            runtime_isolated = False
            result = subprocess.CompletedProcess(command, 2)
        else:
            result = subprocess.run(command, check=False, cwd=source, env=env, stdout=output, stderr=subprocess.STDOUT)
    seconds = round(time.monotonic() - started, 2)
    print(f"{stem}: exit={result.returncode}, seconds={seconds}", flush=True)
    report_path = args.results / f"{stem}.json"
    if report_path.is_file():
        report = json.loads(report_path.read_text())
        report.update(commit=commit, seconds=seconds,
                      python=".".join(map(str, sys.version_info[:2])), platform=sys.platform,
                      private_official_runtime=runtime_isolated)
        report_path.write_text(json.dumps(report, indent=2) + "\n")
    if result.returncode:
        print("\n".join(log.read_text(errors="replace").splitlines()[-70:]), flush=True)
    else:
        cleanup_scratch(private, (original.st_dev, original.st_ino))
    # A runner's ephemeral checkout is retained on failure for diagnosis. The
    # hosted runner reclaims it after artifact upload; local use owns its root.
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", required=True)
    parser.add_argument("--shards", type=int, required=True)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--profile", choices=("full", "upstream"), default="full")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("targets", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not 0 <= args.offset < args.offset + args.workers <= args.shards:
        parser.error("worker range must fit shard count")
    args.results = args.results.resolve()
    args.results.mkdir(parents=True, exist_ok=True)
    args.scratch.mkdir(parents=True, exist_ok=True)
    targets = args.targets[1:] if args.targets[:1] == ["--"] else args.targets
    if args.plan:
        plan = json.loads(args.plan.read_text())
        targets = plan["targets"]

    if args.profile=="upstream" and args.group == f"upstream-{sys.version_info.major}.{sys.version_info.minor}":
        # CI already checks out the immutable manifest. Collect the release's new
        # source-binding suites in the same shard union as earlier Hermes pins.
        manifest=json.loads((ROOT/"tools/upstream_fixtures.json").read_text())
        for item in manifest:
            version=item["path"].removeprefix(".upstream/")
            binding=f"tests/integration/test_v{version}_source_binding.py"
            if not version.isdecimal() or binding in targets or not (ROOT/binding).is_file():
                continue
            upstream=ROOT/item["path"]
            actual=subprocess.check_output(["git","-C",str(upstream),"rev-parse","HEAD"],text=True).strip()
            if actual!=item["ref"]:
                raise ValueError("wrong upstream fixture: "+item["path"])
            os.environ[f"HFC_UPSTREAM_{version}_ROOT"]=str(upstream)
            required=f"HFC_REQUIRE_{version}_PIN"
            FORWARD.add(required)
            os.environ[required]="1"
            paths=sorted((ROOT/"tests/integration").glob(f"test_v{version}_*.py"))
            targets.extend(str(p.relative_to(ROOT)) for p in paths if str(p.relative_to(ROOT)) not in targets)
            if version=="102" and item.get("tag")=="v1.0.2":
                FORWARD.add("HFC_REQUIRE_1002_PIN")
                os.environ["HFC_REQUIRE_1002_PIN"]="1"
                if "tests/integration/test_v1002_source_binding.py" not in targets:
                    targets.append("tests/integration/test_v1002_source_binding.py")
    fixture = Path(os.environ["HFC_FIXED_TAG_SOURCE_ROOT"])
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda index: run_worker(index, args, targets, fixture),
                                range(args.offset, args.offset + args.workers)))
    return int(any(results))


if __name__ == "__main__":
    raise SystemExit(main())
