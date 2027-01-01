"""Regression selection must be complete, deterministic and fail closed."""
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from tools.ci_plan import ROOT, event_scope, exact_changed_paths, native_only, select
from tools.ci_shard import digest, partition, profile_weights, verify


def evidence(nodes, count):
    buckets, _ = partition(nodes, count, {})
    return [{"index": index, "count": count, "collection_count": len(nodes),
             "collection_sha256": digest(nodes), "selected": bucket, "completed": bucket,
             "exit_code": 0, "commit": "a" * 40}
            for index, bucket in enumerate(buckets)]


def test_duration_balancing_preserves_every_case_and_is_order_independent():
    nodes = [f"tests/test_cases.py::test_case[{i}]" for i in range(100)]
    weights = {node: float(100 - index) for index, node in enumerate(nodes)}
    buckets, loads = partition(nodes, 6, weights)
    assert sorted(node for bucket in buckets for node in bucket) == sorted(nodes)
    assert len({node for bucket in buckets for node in bucket}) == 100
    assert max(loads) - min(loads) < 10
    assert partition(list(reversed(nodes)), 6, weights) == (buckets, loads)


def test_shared_runtime_has_one_process_owner_without_losing_cases():
    nodes = [f"case-{index}" for index in range(30)]
    resources = {node: "official_runtime" for node in nodes[:12]}
    parts, _ = partition(nodes, 8, {}, resources)
    assert len([part for part in parts if set(part) & set(resources)]) == 1
    assert sorted(node for part in parts for node in part) == sorted(nodes)
    assert partition(list(reversed(nodes)), 8, {}, resources)[0] == parts


@pytest.mark.parametrize("damage", ["missing", "duplicate", "coverage", "unfinished", "failure", "collection", "commit"])
def test_gate_rejects_incomplete_or_mixed_test_evidence(damage):
    reports = deepcopy(evidence(["a", "b", "c", "d"], 2))
    if damage == "missing":
        reports.pop()
    elif damage == "duplicate":
        reports[1] = deepcopy(reports[0])
    elif damage == "coverage":
        reports[0]["selected"].pop()
    elif damage == "unfinished":
        reports[0]["completed"] = []
    elif damage == "failure":
        reports[0]["exit_code"] = 1
    elif damage == "collection":
        reports[0]["collection_sha256"] = "different"
    elif damage == "commit":
        reports[0]["commit"] = "b" * 40
    with pytest.raises(ValueError):
        verify(reports, 2)


def test_gate_accepts_exact_disjoint_union():
    assert verify(evidence(["a", "b", "c"], 2), 2)["tests"] == 3


def test_upstream_installers_do_not_inherit_full_suite_skip_costs():
    metrics = [f"metrics-{index}" for index in range(3)]
    installs = [f"source-install-{index:02}" for index in range(12)]
    data = {"seconds": dict(zip(metrics, [6.0, 5.0, 4.0]))}
    full, _ = partition(metrics + installs, 6, profile_weights(data, "full"))
    upstream, _ = partition(metrics + installs, 6, profile_weights(data, "upstream"))
    assert any(not set(bucket) & set(installs) for bucket in full)
    assert all(len(set(bucket) & set(installs)) == 2 for bucket in upstream)
    data["upstream_seconds"] = {node: 100.0 for node in installs}
    assert profile_weights(data, "upstream") == data["upstream_seconds"]


def test_measured_upstream_budget_covers_all_pinned_sources_without_duplicates():
    data = json.loads((ROOT / "tools/ci_durations.json").read_text())
    weights = profile_weights(data, "upstream")
    sources = json.loads((ROOT / "tests/fixtures/hermes_upstream_sources.json").read_text())
    for baseline in sources:
        assert ("tests/integration/test_upstream_hermes_compat.py::"
                f"test_pinned_upstream_install_repeat_doctor_restore[{baseline}]") in weights
    # This manifest test used to get the 50 ms fallback despite taking minutes.
    peer = "tests/integration/test_v100_pm_admission_proof.py::test_v100_old_manifest_keeps_progress_as_read_only_peer["
    assert any(node.startswith(peer + "v1.0.1-") and seconds > 0.05 for node, seconds in weights.items())
    buckets, loads = partition(list(weights), 16, weights)
    selected = [node for bucket in buckets for node in bucket]
    assert sorted(selected) == sorted(weights)
    assert len(selected) == len(set(selected))
    assert max(loads) < 900
    # The first measured setup used five minutes. Include that preparation in
    # the twenty-minute target; this is a scheduling estimate, not a CI pass.
    assert max(loads) + 300 < 1200
    assert partition(list(reversed(weights)), 16, weights) == (buckets, loads)


@pytest.mark.parametrize("key,value", [("python", "3.10"), ("platform", "win32")])
def test_gate_checks_actual_python_and_platform(key, value):
    reports = evidence(["a", "b", "c"], 2)
    for report in reports:
        report.update(python="3.9", platform="linux")
    assert verify(reports, 2, expected_python="3.9", expected_platform="linux")
    reports[0][key] = value
    with pytest.raises(ValueError):
        verify(reports, 2, expected_python="3.9", expected_platform="linux")


@pytest.mark.parametrize("paths,mode", [
    (["docs/testing.md"], "docs"),
    (["plugins/hfc6/plugin/adapter.py"], "focused"),
    (["plugins/hfc6/plugin/adapter.py", "docs/testing.md"], "focused"),
    (["plugins/hfc6/plugin/adapter.py", "hermes_feishu_card/install/patcher.py"], "full"),
    (["plugins/hfc6/plugin/adapter.py", "pyproject.toml"], "full"),
    (["plugins/hfc6/plugin/adapter.py", ".github/workflows/hfc6-hosts.yml"], "full"),
    (["plugins/hfc6/plugin/not_existing.py"], "full"),
    (["AGENTS.md", "README.md"], "docs"),
    (["hermes_feishu_card/card_view.py"], "focused"),
    (["hermes_feishu_card/render.py", "hermes_feishu_card/text.py",
      "tests/unit/test_native_tables.py", "tests/unit/test_render.py", "tests/unit/test_text.py"], "focused"),
    (["tests/unit/test_native_tables.py"], "focused"),
    (["tests/unit/test_message_navigation.py"], "full"),
    (["tests/unit/test_official_image_tools.py"], "full"),
    (["tests/unit/test_unknown_new_case.py"], "full"),
    (["tests/unit/test_native_tables.py", "hermes_feishu_card/install/patcher.py"], "full"),
    (["docs/testing.md", "hermes_feishu_card/server.py"], "full"),
    (["hermes_feishu_card/install/patcher.py"], "full"),
    (["hermes_feishu_card/interaction_resolver.py"], "full"),
    (["hermes_feishu_card/new_module.py"], "full"),
    (["pyproject.toml"], "full"),
    ([".github/workflows/tests.yml"], "full"),
    (["tests/fixtures/hermes_upstream_sources.json"], "full"),
    ([], "full"),
])
def test_conservative_change_scope(paths, mode):
    selected, targets = select(paths)
    assert selected == mode
    if mode != "full":
        assert "tests/unit/test_docs.py" in targets
        assert "tests/unit/test_package_metadata.py" in targets


def test_native_scope_keeps_full_latest_host_and_shared_checks():
    paths = ["plugins/hfc6/plugin/adapter.py", "plugins/hfc6/build.py"]
    assert native_only(paths)
    mode, selected = select(paths)
    assert mode == "focused"
    assert "tests/unit/test_ci_regression.py" in selected
    assert not native_only(paths + ["tools/ci_plan.py"])
    assert not native_only(paths + ["hermes_feishu_card/card_view.py"])
    assert not native_only([])
    assert not native_only(["plugins/hfc6/../../pyproject.toml"])
    workflow = yaml.safe_load((ROOT / ".github/workflows/hfc6-hosts.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))
    assert "plugins/hfc6/**" in triggers["pull_request"]["paths"]
    assert "plugins/hfc6/**" in triggers["push"]["paths"]
    assert "native-plugin" in yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]


def test_main_push_runs_historical_only_when_native_impact_unproved():
    native = ["plugins/hfc6/plugin/adapter.py", "docs/testing.md"]
    for event in ("pull_request", "push"):
        mode, targets, impact = event_scope(event, native)
        assert (mode, impact) == ("focused", "native-only")
        assert "tests/unit/test_ci_regression.py" in targets
    assert event_scope("push", ["docs/testing.md"])[::2] == ("docs", "docs-only")
    assert event_scope("pull_request", ["hermes_feishu_card/card_view.py"])[::2] == (
        "focused", "existing-focused")
    for changed in (["hermes_feishu_card/card_view.py"], native + ["pyproject.toml"],
                    native + [".github/workflows/tests.yml"], [], None):
        assert event_scope("push", changed) == ("full", [], "full-or-compatibility")
    assert event_scope("workflow_call", native) == ("full", [], "full-or-compatibility")


def test_native_scope_refuses_symlink_and_deleted_file(tmp_path):
    native = tmp_path / "plugins/hfc6"
    native.mkdir(parents=True)
    private = tmp_path / "shared.py"
    private.write_text("x = 1")
    f = native / "adapter.py"
    try:
        f.symlink_to(private)
    except OSError:
        pytest.skip("symlink creation unavailable on this host")
    assert not native_only(["plugins/hfc6/adapter.py"], tmp_path)
    f.unlink()
    assert not native_only(["plugins/hfc6/adapter.py"], tmp_path)
    f.write_text("x = 1")
    assert native_only(["plugins/hfc6/adapter.py"], tmp_path)


def test_docs_companion_and_docs_only_refuse_unproved_paths(tmp_path):
    native = tmp_path / "plugins/hfc6/adapter.py"
    native.parent.mkdir(parents=True)
    native.write_text("native")
    docs = tmp_path / "docs"
    docs.mkdir()
    source = tmp_path / "shared.py"
    source.write_text("shared")
    doc = docs / "guide.md"
    paths = ["plugins/hfc6/adapter.py", "docs/guide.md"]

    def assert_full():
        assert not native_only(paths, tmp_path)
        for event in ("pull_request", "push"):
            for changed in (paths, [paths[-1]]):
                assert event_scope(event, changed, tmp_path) == (
                    "full", [], "full-or-compatibility")
                assert select(changed, tmp_path) == ("full", [])

    assert_full()  # deleted companion / deleted docs-only patch
    doc.write_text("guide")
    assert native_only(paths, tmp_path)

    doc.unlink()
    try:
        doc.symlink_to(source)
    except OSError:
        pytest.skip("symlink creation unavailable on this host")
    assert_full()  # symlinked leaf
    doc.unlink()
    docs.rmdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "guide.md").write_text("not a proven docs file")
    docs.symlink_to(outside, target_is_directory=True)
    assert_full()  # symlinked ancestor with regular final target


@pytest.mark.parametrize("path", [
    "docs/does-not-exist.md", "docs/../README.md", "docs//testing.md",
    "docs/./testing.md", None,
])
def test_scope_unknown_or_malformed_doc_path_stays_full(path):
    for event in ("pull_request", "push"):
        for paths in ([path], ["plugins/hfc6/plugin/adapter.py", path]):
            assert event_scope(event, paths) == ("full", [], "full-or-compatibility")
            assert select(paths) == ("full", [])


def test_exact_push_scope_is_fail_closed_for_ambiguous_base(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()
    git("init", "-q")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    p = tmp_path / "plugins/hfc6"
    p.mkdir(parents=True)
    f = p / "adapter.py"
    f.write_text("before")
    git("add", ".")
    git("commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    f.write_text("after")
    git("commit", "-qam", "native")
    head = git("rev-parse", "HEAD")
    event = {"ref": "refs/heads/main", "forced": False, "before": base, "after": head}
    assert exact_changed_paths("push", event, tmp_path) == ["plugins/hfc6/adapter.py"]
    assert exact_changed_paths("pull_request", {"pull_request": {"base": {"sha": base}}}, tmp_path) == [
        "plugins/hfc6/adapter.py"]
    for change in ({"before": "0" * 40}, {"before": "f" * 40}, {"after": base}, {"after": None},
                   {"forced": True}, {"ref": "refs/heads/elsewhere"}):
        assert exact_changed_paths("push", {**event, **change}, tmp_path) is None
    assert exact_changed_paths("push", {}, tmp_path) is None
    assert exact_changed_paths("workflow_call", event, tmp_path) is None


def test_full_jobs_keep_all_versions_and_stable_required_contexts():
    jobs = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]
    assert jobs["pytest"]["strategy"]["matrix"]["python-version"] == [
        "3.9", "3.10", "3.11", "3.12", "3.13", "3.14"]
    for name in ("pytest", "pytest-macos", "upstream-hermes-compat"):
        assert jobs[name]["if"] == "always() && needs.plan.result == 'success'"
        assert "tools.ci_shard" in str(jobs[name])
        assert "test \"$PRODUCER_RESULT\" = success" in str(jobs[name])
    assert jobs["upstream-shards"]["strategy"]["matrix"]["slice"] == [0, 1, 2, 3]
    assert jobs["macos-shards"]["strategy"]["matrix"]["slice"] == [0, 1, 2, 3, 4]
    assert {"upstream-hermes-compat", "quality", "feishu-sdk-compat-python314"} <= set(jobs["pytest"]["needs"])
    gate = str(jobs["pytest"])
    for variable in ("UPSTREAM_RESULT", "QUALITY_RESULT", "SDK314_RESULT"):
        assert f'test "${variable}" = success' in gate


def test_upstream_slice_offsets_cover_sixteen_workers_once_and_keep_the_gate():
    jobs = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]
    producer = jobs["upstream-shards"]
    command = next(step["run"] for step in producer["steps"]
                   if "--profile upstream" in step.get("run", ""))
    count, workers, stride = map(int, re.search(
        r"--shards (\d+) --workers (\d+) --offset .*\* (\d+) \)\)", command,
    ).groups())
    indexes = [index for part in producer["strategy"]["matrix"]["slice"]
               for index in range(part * stride, part * stride + workers)]
    assert count == 16 and workers == 4
    assert sorted(indexes) == list(range(count))
    assert producer["timeout-minutes"] == 25
    gate = jobs["upstream-hermes-compat"]
    assert "upstream-shards" in gate["needs"]
    assert '--count 16 --python-version' in str(gate)
    assert 'test "$PRODUCER_RESULT" = success' in str(gate)


def test_issue471_checkout_is_separate_and_required_in_pinned_upstream_matrix():
    from tools.ci_run import FORWARD

    jobs = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]
    steps = jobs["upstream-shards"]["steps"]
    fixtures = {f["name"]: f for f in json.loads((ROOT / "tools/upstream_fixtures.json").read_text(encoding="utf-8"))}
    assert fixtures["Checkout pinned Hermes latest_main"]["ref"].startswith("4e58c721")
    pinned = fixtures["Checkout Hermes issue 471 reported revision"]
    assert pinned["ref"] == "9b904dcc22c23fe8b82834339bbdd96495072e59"
    assert pinned["path"] == ".upstream/issue471_9b904"
    run = next(step for step in steps if "--profile upstream" in step.get("run", ""))
    assert "test_issue471_snapshot_matches_pinned_checkout" in run["run"]
    assert "test_issue471_writer_contract_rejects_before_child" in run["run"]
    assert run["env"]["HFC_REQUIRE_ISSUE471_PIN"] == "1"
    assert "HFC_REQUIRE_ISSUE471_PIN" in FORWARD
    assert "issue471_9b904" in run["env"]["HFC_UPSTREAM_ISSUE471_9B904_ROOT"]
    assert "latest_main" in run["env"]["HFC_CONFIG_WRITER_MAIN_4E58_ROOT"]


def test_background_cohorts_have_exact_inputs_and_cannot_silently_skip():
    from tools.ci_run import FORWARD

    steps = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]["upstream-shards"]["steps"]
    cohort = json.loads((ROOT / "tests/fixtures/hermes_background_sources.json").read_text())
    run = next(step for step in steps if "--profile upstream" in step.get("run", ""))
    assert run["env"]["HFC_REQUIRE_BACKGROUND_COHORTS"] == "1"
    assert "HFC_REQUIRE_BACKGROUND_COHORTS" in FORWARD
    fixtures = {f["path"]: f for f in json.loads((ROOT / "tools/upstream_fixtures.json").read_text(encoding="utf-8"))}
    for name, expected in cohort.items():
        fixture = fixtures.get(f".upstream/background_{name}")
        assert fixture is not None
        assert fixture["ref"] == expected["commit"]
        assert run["env"][f"HFC_UPSTREAM_BACKGROUND_{name.upper()}_ROOT"].endswith(
            f"/.upstream/background_{name}")


def test_macos_slice_offsets_cover_ten_workers_once_and_keep_the_gate():
    jobs = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]
    producer = jobs["macos-shards"]
    command = next(step["run"] for step in producer["steps"]
                   if step.get("name") == "Test isolated duration-balanced shards")
    count, workers, stride = map(int, re.search(
        r"--shards (\d+) --workers (\d+) --offset .*\* (\d+) \)\)", command,
    ).groups())
    indexes = [index for part in producer["strategy"]["matrix"]["slice"]
               for index in range(part * stride, part * stride + workers)]
    assert count == 10 and workers == 2
    assert sorted(indexes) == list(range(count))
    assert producer["timeout-minutes"] == 25
    gate = jobs["pytest-macos"]
    assert "macos-shards" in gate["needs"]
    assert '--group "macos" --count 10 --python-version 3.12 --platform darwin' in str(gate)
    assert 'test "$PRODUCER_RESULT" = success' in str(gate)


@pytest.mark.parametrize("damage", [None, "old-six", "missing", "duplicate"])
def test_macos_ten_shard_gate_requires_the_complete_disjoint_union(damage):
    reports = evidence([f"case-{index}" for index in range(101)], 10)
    if damage == "old-six":
        reports = evidence([f"case-{index}" for index in range(101)], 6)
    elif damage == "missing":
        reports.pop()
    elif damage == "duplicate":
        reports[-1] = deepcopy(reports[0])
    if damage is None:
        assert verify(reports, 10)["tests"] == 101
    else:
        with pytest.raises(ValueError, match="missing or duplicate shard"):
            verify(reports, 10)


def test_full_timing_refresh_includes_admission_work_without_losing_cases():
    data = json.loads((ROOT / "tools/ci_durations.json").read_text())
    weights = profile_weights(data, "full")
    assert weights[("tests/integration/test_session_authority_completion.py::"
                    "test_unknown_admission_is_native_before_first_card_event[0224-seam]")] > 1
    # Retain the real collection size, including the short unhinted cases.
    nodes = list(weights) + [
        f"tests/new_case.py::test_without_a_timing_hint[{index}]"
        for index in range(data["full_evidence"]["collection_count"] - len(weights))
    ]
    buckets, loads = partition(nodes, 10, weights)
    assert sorted(node for bucket in buckets for node in bucket) == sorted(nodes)
    assert len({node for bucket in buckets for node in bucket}) == len(nodes)
    assert partition(list(reversed(nodes)), 10, weights) == (buckets, loads)
    assert max(loads) - min(loads) < 1


@pytest.mark.parametrize("profile", ["full", "upstream"])
def test_real_parallel_runner_isolates_source_home_state_and_temp(tmp_path, profile):
    root = tmp_path / "fixture-repo"
    (root / "tools").mkdir(parents=True)
    (root / "tests").mkdir()
    for name in ("ci_run.py", "ci_shard.py", "ci_durations.json", "preflight.py", "preflight_routes.json"):
        shutil.copyfile(ROOT / "tools" / name, root / "tools" / name)
    (root / "tests/test_isolation.py").write_text('''
import os
from pathlib import Path
import pytest

@pytest.mark.parametrize("case", [0, 1])
def test_private_worker(case):
    assert "FEISHU_APP_SECRET" not in os.environ
    assert "HERMES_HOME" not in os.environ
    assert "HFC_CONTROL_TOKEN" not in os.environ
    assert "HFC_CONFIG_WRITER_SECRET" not in os.environ
    assert "HFC_CONFIG_WRITER_PRODUCTION_ROOT" not in os.environ
    for suffix in ("PM_MAIN", "CF4", "RC2", "0224", "MAIN_4E58"):
        assert os.environ["HFC_CONFIG_WRITER_" + suffix + "_ROOT"] == "/immutable-fixture/" + suffix
    assert os.environ["HFC_REQUIRE_PM_GENERATION"] == "1"
    assert Path.home() != Path(os.environ["FORBIDDEN_HOME"])
    for path in (Path("exclusive"), Path.home()/"exclusive",
                 Path(os.environ["TMPDIR"])/"exclusive",
                 Path(os.environ["HERMES_FEISHU_CARD_STATE_DIR"])/"exclusive"):
        with path.open("x") as output:
            output.write(str(case))
''')
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "isolated runner fixture"], cwd=root, check=True)
    env = dict(os.environ, HFC_FIXED_TAG_SOURCE_ROOT=str(tmp_path / "fixed-read-only"),
               FORBIDDEN_HOME=str(Path.home()), FEISHU_APP_SECRET="secret-canary",
               HERMES_HOME="/do-not-touch-production", HFC_CONTROL_TOKEN="token-canary")
    env.update({"HFC_CONFIG_WRITER_" + suffix + "_ROOT": "/immutable-fixture/" + suffix
                for suffix in ("PM_MAIN", "CF4", "RC2", "0224", "MAIN_4E58")})
    env.update(HFC_REQUIRE_PM_GENERATION="1", HFC_CONFIG_WRITER_SECRET="must-not-leak",
               HFC_CONFIG_WRITER_PRODUCTION_ROOT="/do-not-forward-production")
    env.pop("PYTHONPATH", None)
    result = subprocess.run([
        sys.executable, "-m", "tools.ci_run", "--group", "probe", "--shards", "2", "--workers", "2",
        "--profile", profile,
        "--results", str(tmp_path / "results"), "--scratch", str(tmp_path / "scratch"),
        "--", "tests/test_isolation.py",
    ], check=False, cwd=root, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    reports = [json.loads(p.read_text()) for p in (tmp_path / "results").glob("probe-*.json")]
    assert verify(reports, 2)["tests"] == 2
    assert {report["profile"] for report in reports} == {profile}
    assert not (root / "exclusive").exists()


def test_parallel_shared_wheel_fixture_keeps_its_write_guard(tmp_path):
    root = tmp_path / "fixture-repo"
    (root / "tools").mkdir(parents=True)
    (root / "tests").mkdir()
    for name in ("ci_run.py", "ci_shard.py", "ci_durations.json", "preflight.py", "preflight_routes.json"):
        shutil.copyfile(ROOT / "tools" / name, root / "tools" / name)
    fixture = '''
import os, time
from pathlib import Path
import pytest

@pytest.fixture(scope="module")
def official_runtime():
    sensor = Path(os.environ["CI_TEST_SHARED_RUNTIME"])/"sitecustomize.py"
    with sensor.open("x") as output:
        output.write("preserve caller customization guard")
    try:
        yield sensor
    finally:
        sensor.unlink()

def test_official(official_runtime):
    assert official_runtime.is_file()
    time.sleep(0.2)
'''
    for name in ("test_official_a.py", "test_official_b.py"):
        (root / "tests" / name).write_text(fixture)
    (root / "tests/test_plain.py").write_text("def test_a(): pass\ndef test_b(): pass\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "shared fixture guard"], cwd=root, check=True)
    shared = tmp_path / "shared-runtime"
    shared.mkdir()
    env = dict(os.environ, CI_TEST_SHARED_RUNTIME=str(shared),
               HFC_FIXED_TAG_SOURCE_ROOT=str(tmp_path / "fixed-read-only"),
               HFC_CI_PRIVATE_OFFICIAL_RUNTIME="1")  # Caller cannot forge the proof.
    env.pop("PYTHONPATH", None)
    result = subprocess.run([
        sys.executable, "-m", "tools.ci_run", "--group", "upstream-probe", "--profile", "upstream",
        "--shards", "2", "--workers", "2", "--results", str(tmp_path / "results"),
        "--scratch", str(tmp_path / "scratch"), "--", "tests",
    ], check=False, cwd=root, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    reports = [json.loads(p.read_text()) for p in (tmp_path / "results").glob("upstream-probe-*.json")]
    assert verify(reports, 2)["tests"] == 4
    owners = [report for report in reports
              if any("test_official" in node for node in report["selected"])]
    assert len(owners) == 1
    assert not (shared / "sitecustomize.py").exists()
    assert not any(report["private_official_runtime"] for report in reports)


def test_real_parallel_workers_get_distinct_wheel_prefix_and_customization(tmp_path):
    root = tmp_path / "fixture-repo"
    (root / "tools").mkdir(parents=True)
    (root / "tests").mkdir()
    for name in ("ci_run.py", "ci_shard.py", "ci_durations.json", "preflight.py", "preflight_routes.json"):
        shutil.copyfile(ROOT / "tools" / name, root / "tools" / name)
    wheel = tmp_path / "hfc_ci_runtime_probe-0.0.0-py3-none-any.whl"
    info = "hfc_ci_runtime_probe-0.0.0.dist-info"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("ci_runtime_probe.py", "VALUE = 'ordinary-wheel'\n")
        archive.writestr(info + "/METADATA", "Metadata-Version: 2.1\nName: hfc-ci-runtime-probe\nVersion: 0.0.0\n")
        archive.writestr(info + "/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        archive.writestr(info + "/RECORD", "")
    fixture = r'''
import json, os, subprocess, time
from pathlib import Path
import pytest

@pytest.fixture(scope="module")
def official_runtime():
    python = Path(os.environ["HFC_LEGACY_PLUGIN_PYTHON"])
    probe = json.loads(subprocess.check_output([str(python), "-I", "-c",
        "import json,sys,sysconfig,ci_runtime_probe as p;"
        "print(json.dumps([sys.prefix,sysconfig.get_paths()['purelib'],p.__file__,p.VALUE]))"], text=True))
    prefix, site, origin = map(Path, probe[:3])
    assert probe[3] == "ordinary-wheel"
    assert prefix != Path(os.environ["CI_TEST_BORROWED_PREFIX"])
    assert prefix in site.parents and site in origin.parents
    assert "site-packages" in origin.parts
    sensor, pth = site/"sitecustomize.py", site/"hfc-ci-probe.pth"
    tag = str(os.getpid())
    with sensor.open("x") as output:
        output.write("OWNER = " + repr(tag) + "\n")
    with pth.open("x") as output:
        output.write("import os; os.environ['HFC_CI_PTH_OWNER'] = " + repr(tag) + "\n")
    capture = Path(os.environ["CI_TEST_CAPTURE"])
    (capture/(tag + ".json")).write_text(json.dumps(dict(prefix=str(prefix), site=str(site), origin=str(origin))))
    try:
        deadline = time.monotonic() + 30
        while len(list(capture.glob("*.json"))) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert len(list(capture.glob("*.json"))) == 2, "both worker runtimes must coexist"
        result = json.loads(subprocess.check_output([str(python), "-I", "-c",
            "import json,os,sitecustomize;print(json.dumps([sitecustomize.OWNER,os.environ['HFC_CI_PTH_OWNER']]))"], text=True))
        assert result == [tag, tag]
        yield prefix
    finally:
        sensor.unlink()
        pth.unlink()

def test_official(official_runtime):
    assert official_runtime.is_dir()
'''
    for name in ("test_official_a.py", "test_official_b.py"):
        (root / "tests" / name).write_text(fixture)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "private ordinary runtime fixture"], cwd=root, check=True)
    capture = tmp_path / "capture"
    capture.mkdir()
    env = dict(os.environ, HFC_LEGACY_PLUGIN_PYTHON=sys.executable, HFC_TEST_WHEEL=str(wheel),
               HFC_FIXED_TAG_SOURCE_ROOT=str(tmp_path / "fixed-read-only"),
               CI_TEST_BORROWED_PREFIX=sys.prefix, CI_TEST_CAPTURE=str(capture))
    env.pop("PYTHONPATH", None)
    import sysconfig
    site = Path(sysconfig.get_paths()["purelib"])
    protected = [site / "sitecustomize.py", site / "hfc-ci-probe.pth"]
    before = {path: path.read_bytes() if path.exists() else None for path in protected}
    result = subprocess.run([
        sys.executable, "-m", "tools.ci_run", "--group", "private-probe", "--profile", "upstream",
        "--shards", "2", "--workers", "2", "--results", str(tmp_path / "results"),
        "--scratch", str(tmp_path / "scratch"), "--", "tests",
    ], check=False, cwd=root, env=env, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    reports = [json.loads(p.read_text()) for p in (tmp_path / "results").glob("private-probe-*.json")]
    assert verify(reports, 2)["tests"] == 2
    assert all(report["private_official_runtime"] for report in reports)
    assert all(len(report["selected"]) == 1 for report in reports)
    observations = [json.loads(path.read_text()) for path in capture.glob("*.json")]
    assert len({item["prefix"] for item in observations}) == 2
    assert len({item["site"] for item in observations}) == 2
    assert {path: path.read_bytes() if path.exists() else None for path in protected} == before


def test_missing_private_runtime_wheel_blocks_every_worker_before_collection(tmp_path):
    root = tmp_path / "fixture-repo"
    (root / "tools").mkdir(parents=True)
    (root / "tests").mkdir()
    for name in ("ci_run.py", "ci_shard.py", "ci_durations.json", "preflight.py", "preflight_routes.json"):
        shutil.copyfile(ROOT / "tools" / name, root / "tools" / name)
    (root / "tests/test_forbidden.py").write_text("raise AssertionError('must not collect after preparation failure')\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "failed runtime preparation fixture"], cwd=root, check=True)
    env = dict(os.environ, HFC_LEGACY_PLUGIN_PYTHON=sys.executable,
               HFC_FIXED_TAG_SOURCE_ROOT=str(tmp_path / "fixed-read-only"))
    env.pop("HFC_TEST_WHEEL", None)
    env.pop("PYTHONPATH", None)
    results = tmp_path / "results"
    result = subprocess.run([
        sys.executable, "-m", "tools.ci_run", "--group", "blocked", "--profile", "upstream",
        "--shards", "2", "--workers", "2", "--results", str(results),
        "--scratch", str(tmp_path / "scratch"), "--", "tests",
    ], check=False, cwd=root, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0
    assert result.stdout.count("private ordinary-wheel runtime preparation failed: ValueError") == 2
    assert not list(results.glob("*.json"))
    assert not list(results.glob("*.xml"))
    with pytest.raises(ValueError, match="missing or duplicate shard"):
        verify([], 2)


def test_pytest_plugin_reports_actual_completion_and_preserves_failure(tmp_path):
    (tmp_path / "test_nodes.py").write_text('''
import pytest
@pytest.mark.parametrize("case", range(8))
def test_case(case):
    assert case != 3
''')
    reports = []
    codes = []
    for index in range(2):
        path = tmp_path / f"report-{index}.json"
        env = dict(os.environ, PYTHONPATH=str(ROOT), PYTEST_ADDOPTS="")
        result = subprocess.run([
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tools.ci_shard",
            "--hfc-shard-index", str(index), "--hfc-shard-count", "2",
            "--hfc-shard-report", str(path), "test_nodes.py",
        ], check=False, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
        codes.append(result.returncode)
        reports.append(json.loads(path.read_text()))
    assert sorted(codes) == [0, 1]
    assert len({node for report in reports for node in report["selected"]}) == 8
    assert sum(len(report["completed"]) for report in reports) == 8
    with pytest.raises(ValueError, match="failed"):
        verify(reports, 2)


def test_progress_file_tracks_running_node_and_stays_out_of_report_evidence(tmp_path):
    (tmp_path / "test_nodes.py").write_text('''
import time
import pytest
@pytest.mark.parametrize("case", range(6))
def test_case(case):
    if case == 2:
        time.sleep(2)
''')
    report = tmp_path / "shard-0.json"
    progress = tmp_path / "shard-0.progress"
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTEST_ADDOPTS="")
    result = subprocess.run([
        sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tools.ci_shard",
        "--hfc-shard-index", "0", "--hfc-shard-count", "1",
        "--hfc-shard-report", str(report), "--hfc-progress-report", str(progress),
        "test_nodes.py",
    ], check=False, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0
    payload = json.loads(progress.read_text())
    assert payload["schema"] == 1 and payload["kind"] == "progress"
    # The file retains the last observed node after the run completes.
    assert payload["node"].endswith("[5]")
    # remaining counts the last node whose teardown has not completed yet.
    assert payload["ordinal"] == 6 and payload["remaining"] == 1
    final = json.loads(report.read_text())
    assert sorted(final["completed"]) == sorted(final["selected"])
    # The diagnostics file name must not match the report glob used by ci_shard
    # verify consumers or ci_run report collection.
    assert list(tmp_path.glob("shard-*.json")) != [progress]
    assert sorted(path.name for path in tmp_path.glob("shard-*.json")) == ["shard-0.json"]


def test_killed_worker_leaves_progress_evidence_without_final_report(tmp_path):
    (tmp_path / "test_nodes.py").write_text('''
import os, signal, time
import pytest
def test_case():
    time.sleep(2)
    os.kill(os.getpid(), signal.SIGKILL)
''')
    report = tmp_path / "shard-0.json"
    progress = tmp_path / "shard-0.progress"
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTEST_ADDOPTS="")
    result = subprocess.run([
        sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tools.ci_shard",
        "--hfc-shard-index", "0", "--hfc-shard-count", "1",
        "--hfc-shard-report", str(report), "--hfc-progress-report", str(progress),
        "test_nodes.py",
    ], check=False, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0
    assert progress.exists(), "killed worker must retain its current-node evidence"
    payload = json.loads(progress.read_text())
    assert payload["node"] == "test_nodes.py::test_case"
    assert not report.exists(), "no final shard report may exist for a killed worker"
    with pytest.raises(ValueError, match="missing or duplicate shard|not a shard report"):
        verify([json.loads(progress.read_text())], 1)


@pytest.mark.parametrize(
    "mode,slices,versions",
    [
        ("full", [0, 1, 2], ["3.9", "3.10", "3.11", "3.12", "3.13", "3.14"]),
        ("focused", [0, 1], ["3.12"]),
        ("docs", [0], ["3.12"]),
    ],
)
def test_linux_plan_preserves_scope_and_assigns_full_twelve_shards(
    tmp_path, monkeypatch, mode, slices, versions
):
    from tools import ci_plan

    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"sha": "HEAD"}}}))
    output = tmp_path / "outputs"
    plan = tmp_path / "plan.json"
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    paths = {"full": ["hermes_feishu_card/server.py"], "focused": ["plugins/hfc6/plugin/adapter.py"],
             "docs": ["docs/testing.md"]}[mode]
    # Exact diff resolution is independently exercised against a real Git repo.
    # This tests actual scope classification and the producer/gate matrix.
    monkeypatch.setattr(ci_plan, "exact_changed_paths", lambda event_name, event: paths)
    monkeypatch.setattr(sys, "argv", ["ci_plan", "--output", str(plan)])
    ci_plan.main()
    exported = dict(line.split("=", 1) for line in output.read_text().splitlines())
    assert exported["mode"] == mode
    assert json.loads(exported["pytest_matrix"]) == {
        "python-version": versions, "slice": slices,
    }
    assert json.loads(plan.read_text())["mode"] == mode


@pytest.mark.parametrize(
    "mode,slices,count,workers",
    [("full", [0, 1, 2], 12, 4), ("focused", [0, 1], 8, 4), ("docs", [0], 3, 3)],
)
def test_linux_workflow_executes_matching_producer_and_gate_counts(
    tmp_path, mode, slices, count, workers
):
    jobs = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]
    producer = jobs["pytest-shards"]
    assert producer["timeout-minutes"] == 25
    command = next(step["run"] for step in producer["steps"]
                   if step.get("name") == "Test isolated duration-balanced shards")
    gate = next(step["run"] for step in jobs["pytest"]["steps"]
                if step.get("name") == "Verify every planned case finished exactly once")
    env = {**os.environ, "REGRESSION_MODE": mode, "RUNNER_TEMP": str(tmp_path),
           "GITHUB_STEP_SUMMARY": str(tmp_path / "summary")}
    for name in ("PRODUCER_RESULT", "UPSTREAM_RESULT", "QUALITY_RESULT", "SDK314_RESULT"):
        env[name] = "success"
    capture = 'python() { printf "%s\\n" "$@"; }\n'
    indexes = []
    for part in slices:
        actual = command.replace("${{ matrix.python-version }}", "3.12").replace(
            "${{ matrix.slice }}", str(part)
        )
        result = subprocess.run(["bash", "-e", "-c", capture + actual],
                                env=env, capture_output=True, text=True, check=True)
        args = result.stdout.splitlines()
        assert int(args[args.index("--shards") + 1]) == count
        assert int(args[args.index("--workers") + 1]) == workers
        offset = int(args[args.index("--offset") + 1])
        indexes.extend(range(offset, offset + workers))
    assert sorted(indexes) == list(range(count))
    actual_gate = gate.replace("${{ matrix.python-version }}", "3.12")
    result = subprocess.run(["bash", "-e", "-c", capture + actual_gate],
                            env=env, capture_output=True, text=True, check=True)
    args = result.stdout.splitlines()
    assert int(args[args.index("--count") + 1]) == count
    assert args[args.index("--group") + 1] == "linux-3.12"


@pytest.mark.parametrize("damage", [None, "old-eight", "missing", "duplicate"])
def test_linux_full_twelve_shard_gate_keeps_complete_disjoint_union(damage):
    reports = evidence([f"linux-case-{index}" for index in range(103)], 12)
    if damage == "old-eight":
        reports = evidence([f"linux-case-{index}" for index in range(103)], 8)
    elif damage == "missing":
        reports.pop()
    elif damage == "duplicate":
        reports[-1] = deepcopy(reports[0])
    if damage is None:
        assert verify(reports, 12)["tests"] == 103
    else:
        with pytest.raises(ValueError, match="missing or duplicate shard"):
            verify(reports, 12)


def test_linux_measured_weight_refresh_keeps_twenty_minute_estimate_margin():
    data = json.loads((ROOT / "tools/ci_durations.json").read_text())
    weights = profile_weights(data, "full")
    measured = data["full_evidence"]
    assert measured["completed_shard_reports"] == 42
    assert measured["missing_final_reports"] == 6
    assert measured["completed_producer_jobs"] == 7 and measured["cancelled_producer_jobs"] == 5
    assert measured["collection_count"] == 7526
    historical = ("tests/unit/test_hybrid_gateway_ownership.py::"
                  "test_exact_historical_504_install_remains_inspectable_and_restorable[738]")
    assert weights[historical] >= 600
    assert all(value >= 1 for value in weights.values())
    nodes = list(weights) + [f"unmeasured-{index}" for index in range(7526 - len(weights))]
    buckets, loads = partition(nodes, 12, weights)
    assert sorted(node for bucket in buckets for node in bucket) == sorted(nodes)
    assert len({node for bucket in buckets for node in bucket}) == len(nodes)
    assert max(loads) < 1000
    observed_overhead = sum(measured[key] for key in (
        "pre_test_max_seconds", "post_test_max_seconds",
        "worker_non_junit_max_seconds", "orchestration_max_seconds",
    ))
    assert observed_overhead == pytest.approx(74.102)
    allowance = measured["estimated_preparation_allowance_seconds"]
    assert allowance == 120 and allowance > observed_overhead
    # The allowance covers observed independent maxima plus scheduling margin;
    # this is not a CI completion guarantee or a runner-queue budget.
    assert measured["allowance_excludes_queue"] is True
    assert max(loads) + allowance < 1200


def test_python314_feishu_sdk_compat_runs_legacy_then_exact_hermes_pair():
    jobs = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]
    steps = jobs["feishu-sdk-compat-python314"]["steps"]
    names = [step.get("name") for step in steps]
    pinned_name = "Test official Hermes v0.23.5 Feishu SDK compatibility"
    assert names.index("Test Python 3.14 semantic slice fingerprints") < names.index(pinned_name)

    legacy_install = next(step for step in steps if step.get("name") == "Install exact Feishu WebSocket compatibility matrix")
    assert 'python -m pip install "lark-oapi==1.6.8" "websockets==15.0.1"' in legacy_install["run"]

    legacy_test = next(step for step in steps if step.get("name") == "Test live handler compatibility")
    assert legacy_test["env"] == {
        "HFC_EXPECTED_LARK_OAPI": "1.6.8",
        "HFC_EXPECTED_WEBSOCKETS": "15.0.1",
    }
    command = legacy_test["run"]

    pinned = next(step for step in steps if step.get("name") == pinned_name)
    assert pinned["env"] == {
        "HFC_EXPECTED_LARK_OAPI": "1.7.5",
        "HFC_EXPECTED_WEBSOCKETS": "15.0.1",
    }
    install, test = pinned["run"].strip().splitlines()
    assert install == 'python -m pip install "lark-oapi==1.7.5" "websockets==15.0.1"'
    assert test == command


def test_native_stable_release_gate_and_rolling_main_watch_are_independent():
    workflow = yaml.safe_load((ROOT / ".github/workflows/hfc6-hosts.yml").read_text(encoding="utf-8"))
    triggers = workflow.get("on", workflow.get(True))
    assert triggers["schedule"] and "workflow_dispatch" in triggers
    assert workflow["permissions"] == {"contents": "read"}
    jobs = workflow["jobs"]
    hosts = jobs["hosts"]
    assert hosts["strategy"]["fail-fast"] is False
    assert hosts["strategy"]["matrix"]["channel"] == (
        "${{ fromJSON((github.event_name == 'schedule' || github.event_name == 'workflow_dispatch') "
        """&& '["stable","main"]' || '["stable"]') }}"""
    )
    assert "continue-on-error" not in hosts
    steps = "\n".join(step.get("run", "") for step in hosts["steps"])
    for required in ("releases/latest", "refs/heads/main", "--hermes-commit", "--extended",
                     ".restored_config", ".snapshot_unchanged", ".same_session_key", "sha256sum"):
        assert required in steps
    compare = jobs["same-package"]
    assert compare["needs"] == "hosts"
    assert compare["if"] == "${{ always() && !cancelled() }}"
    assert compare["steps"][0]["with"] == {"name": "hfc6-stable-report", "path": "${{ runner.temp }}/stable-report"}
    rebuild = compare["steps"][-1]["run"]
    for required in ("package.py build", "sha256sum", "stable-report/report.json", ".result",
                     ".restored_config", ".snapshot_unchanged", ".same_session_key", ".archive_sha256 == $digest"):
        assert required in rebuild
    assert "hfc6-main-report" not in rebuild
    watch = jobs["rolling-main-package"]
    assert watch["needs"] == "hosts"
    assert watch["if"] == ("${{ always() && !cancelled() && "
                           "(github.event_name == 'schedule' || github.event_name == 'workflow_dispatch') }}")
    assert "continue-on-error" not in watch
    assert ".[0].archive_sha256 == .[1].archive_sha256" in watch["steps"][-1]["run"]
    assert "checks/hfc6-{stable,main}-report/report.json" in watch["steps"][-1]["run"]
    catalog = jobs["feishu-catalog"]["steps"][-1]["run"]
    assert "hermes-official-plugins" in catalog and 'select(.path=="feishu"' in catalog
    assert "::warning::" in catalog
