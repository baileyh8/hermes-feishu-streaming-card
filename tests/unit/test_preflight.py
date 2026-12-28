"""Contributor preflight reports real results without exposing local state."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


_spec = importlib.util.spec_from_file_location("hfc_contributor_preflight", Path(__file__).resolve().parents[2] / "tools/preflight.py")
preflight = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(preflight)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "private-checkout"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\nname = "hermes-feishu-streaming-card"\nversion = "0.0.0"\n')
    package = root / "hermes_feishu_card"
    package.mkdir()
    (package / "__init__.py").write_text('__version__ = "0.0.0"\n')
    provenance = package / "install/_native_hook_provenance/provenance.json"
    provenance.parent.mkdir(parents=True)
    source = b"fixed fixture\n"
    fixture = tmp_path / "private-fixed-source"
    (fixture / "gateway").mkdir(parents=True)
    (fixture / "gateway/run.py").write_bytes(source)
    (fixture / "README.md").write_text("Fixture documentation\n")
    subprocess.run(["git", "init", "-q", str(fixture)], check=True)
    _commit_all(fixture, "fixed source")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=fixture, text=True).strip()
    provenance.write_text(json.dumps({"commit": commit, "files": [{"relative_path": "gateway/run.py",
        "sha256": "sha256:" + hashlib.sha256(source).hexdigest()}]}))
    (root / "tests/unit").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "fixture"], cwd=root, check=True)
    return root, fixture


def invoke(capsys, repo, args, *, missing=False):
    root, fixture = repo
    env = dict(os.environ, HFC_FIXED_TAG_SOURCE_ROOT=str(fixture if not missing else fixture / "missing"),
               FEISHU_APP_SECRET="sensitive-canary", HERMES_HOME="/private/production-hermes")
    code = preflight.main(args, root=root, cwd=root, environ=env)
    output = capsys.readouterr()
    report = json.loads(output.out)
    assert str(root) not in output.out
    assert str(fixture) not in output.out
    assert "sensitive-canary" not in output.out
    assert "/private/production-hermes" not in output.out
    assert env["HERMES_HOME"] == "/private/production-hermes"
    return code, report, output.err


def test_check_only_is_readonly_and_never_claims_test_pass(repo, capsys, monkeypatch):
    monkeypatch.setattr(preflight.tempfile, "mkdtemp", lambda **kwargs: pytest.fail("check-only created state"))
    code, report, _ = invoke(capsys, repo, ["--check-only"])
    assert code == 0
    assert report["status"] == "ready"
    assert report["fixture"]["status"] == "verified"
    assert report["pytest"] == {"status": "not_run", "exit_code": None}
    assert report["state_dir"]["created"] is False


def test_task_presentation_and_rules_changes_select_their_contract_tests():
    targets, groups, unknown = preflight.select_targets([
        "AGENTS.md", "hermes_feishu_card/render_options.py",
        "hermes_feishu_card/preview_template.html", "hermes_feishu_card/reading.py",
        "hermes_feishu_card/presentation.py", "hermes_feishu_card/preview.py",
        "hermes_feishu_card/subscription_usage.py",
        "hermes_feishu_card/session.py", "hermes_feishu_card/session_store.py",
    ], [])
    assert unknown == 0
    assert set(groups) == {"docs", "appearance", "runtime", "quota", "render"}
    assert {"tests/unit/test_docs.py", "tests/unit/test_card_preview.py",
            "tests/integration/test_server.py", "tests/unit/test_subscription_usage.py",
            "tests/unit/test_session_store.py"} <= set(targets)


@pytest.mark.parametrize(("source", "group", "required"), [
    ("hermes_feishu_card/completion_notification.py", "runtime", {
        "tests/unit/test_completion_notification.py",
    }),
    ("hermes_feishu_card/card_segmentation.py", "render", {
        "tests/unit/test_card_segmentation.py",
        "tests/unit/test_render_segmented.py",
        "tests/integration/test_server_segmented.py",
    }),
    ("hermes_feishu_card/config_rules.py", "config", {
        "tests/unit/test_config_over_limit.py",
    }),
])
def test_completion_and_segmentation_changes_select_their_contracts(source, group, required):
    targets, groups, unknown = preflight.select_targets([source], [])
    assert unknown == 0
    assert group in groups
    assert required <= set(targets)


@pytest.mark.parametrize("family", [110, 111, 112])
def test_11x_writer_routes_include_exact_source_and_admission_contracts(family):
    targets, groups, unknown = preflight.select_targets(
        [f"hermes_feishu_card/install/_writer_{family}.py"], []
    )
    assert unknown == 0
    assert {"install", "install_transactions", "compat_11x"} <= set(groups)
    assert {
        "tests/integration/test_v110_admission_binding.py",
        "tests/integration/test_v110_source_binding.py",
        "tests/integration/test_v111_admission_binding.py",
        "tests/integration/test_v111_source_binding.py",
        "tests/integration/test_v112_admission_binding.py",
        "tests/integration/test_v112_source_binding.py",
        "tests/integration/test_v112_community_source_binding.py",
    } <= set(targets)


def test_every_active_runtime_file_has_an_explicit_test_route():
    """A new module must name a contract suite before focused CI can select it."""
    for path in (preflight.ROOT / "hermes_feishu_card").rglob("*.py"):
        if "_native_hook_provenance" in path.parts:
            continue
        targets, groups, unknown = preflight.select_targets(
            [path.relative_to(preflight.ROOT).as_posix()], []
        )
        assert unknown == 0, path.name
        assert groups and targets, path.name
        assert all((preflight.ROOT / target).is_file() for target in targets)


def test_unknown_installer_module_requires_an_explicit_route():
    targets, groups, unknown = preflight.select_targets(
        ["hermes_feishu_card/install/unreviewed_new_mutation.py"], []
    )
    assert (targets, groups, unknown) == ([], [], 1)


def test_routing_manifest_changes_exercise_the_routing_contract():
    targets, groups, unknown = preflight.select_targets(
        ["tools/preflight_routes.json"], []
    )
    assert groups == ["preflight"] and unknown == 0
    assert "tests/unit/test_preflight.py" in targets


@pytest.mark.skipif(not shutil.rmtree.avoids_symlink_attacks, reason="fd-safe cleanup required")
def test_successful_cleanup_keeps_evidence_and_never_follows_child_symlinks(tmp_path, monkeypatch):
    private = tmp_path / "owned-run"
    private.mkdir()
    original = private.stat()
    outside = tmp_path / "shared-fixture"
    outside.mkdir()
    (outside / "canary").write_text("preserve")
    (private / "pytest").mkdir()
    (private / "pytest/source").symlink_to(outside, target_is_directory=True)
    (private / "home").mkdir()
    (private / "state").mkdir()
    (private / "pytest.log").write_text("proof")
    monkeypatch.setattr(preflight, "_scratch_reference_state", lambda path: "unused")
    result = preflight.cleanup_scratch(private, (original.st_dev, original.st_ino))
    assert result["status"] == "reclaimed"
    assert list(private.iterdir()) == [private / "pytest.log"]
    assert (outside / "canary").read_text() == "preserve"


@pytest.mark.parametrize("references", ["busy", "unknown"])
def test_cleanup_retains_possible_live_scratch(tmp_path, monkeypatch, references):
    original = tmp_path.stat()
    (tmp_path / "pytest").mkdir()
    (tmp_path / "pytest/canary").write_text("in use")
    monkeypatch.setattr(preflight, "_scratch_reference_state", lambda path: references)
    result = preflight.cleanup_scratch(tmp_path, (original.st_dev, original.st_ino))
    assert result["status"].startswith("retained_")
    assert (tmp_path / "pytest/canary").read_text() == "in use"


def test_cleanup_rejects_changed_root_before_reference_probe(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, "_scratch_reference_state", lambda path: pytest.fail("unowned root probed"))
    assert preflight.cleanup_scratch(tmp_path, (-1, -1))["status"] == "retained_identity_changed"


def test_successful_suite_can_keep_full_scratch_for_retest(repo, capsys, monkeypatch):
    root, _ = repo
    (root / "tests/unit/test_example.py").write_text("def test_ok(tmp_path):\n    (tmp_path / 'retest.txt').write_text('retain')\n")
    monkeypatch.setattr(preflight, "cleanup_scratch", lambda *args: pytest.fail("explicit keep ignored"))
    code, report, stderr = invoke(capsys, repo, ["--suite", "full", "--keep-artifacts"])
    assert code == 0 and report["cleanup"]["status"] == "retained_requested"
    assert (Path(stderr.strip().split("private local log: ")[-1]).parent / "pytest").is_dir()


def test_missing_fixture_reports_incomplete_and_blocks_full(repo, capsys, monkeypatch):
    monkeypatch.setattr(preflight, "execute_suite", lambda *args: pytest.fail("pytest started without required fixture"))
    for args in ([], ["--suite", "full"]):
        code, report, _ = invoke(capsys, repo, args, missing=True)
        assert code == 2
        assert report["fixture"]["status"] == "missing"
        assert report["pytest"]["status"] == "not_run"
        assert report["status"] in {"incomplete", "blocked"}


def test_wrong_fixture_is_not_reported_ready(repo, capsys):
    (repo[1] / "gateway/run.py").write_text("different source")
    code, report, _ = invoke(capsys, repo, ["--check-only"])
    assert code == 2
    assert report["fixture"]["status"] == "digest_mismatch"


@pytest.mark.parametrize("condition,status", [
    ("archive", "git_checkout_required"),
    ("wrong_commit", "commit_mismatch"),
    ("dirty_worktree", "dirty"),
    ("dirty_index", "dirty"),
    ("untracked", "dirty"),
    ("nested", "git_root_mismatch"),
])
def test_matching_hashes_require_clean_exact_git_checkout(repo, capsys, monkeypatch, condition, status):
    root, fixture = repo
    if condition == "archive":
        shutil.rmtree(fixture / ".git")
    elif condition == "wrong_commit":
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "--allow-empty", "-qm", "different commit, same files"], cwd=fixture, check=True)
    elif condition in {"dirty_worktree", "dirty_index"}:
        (fixture / "README.md").write_text("Changed outside the hashed files\n")
        if condition == "dirty_index":
            subprocess.run(["git", "add", "README.md"], cwd=fixture, check=True)
    elif condition == "untracked":
        (fixture / "local.py").write_text("# unexpected local source\n")
    else:
        parent = root / "nested-source"
        parent.mkdir()
        moved = parent / fixture.name
        shutil.move(str(fixture), moved)
        shutil.rmtree(moved / ".git")
        fixture = moved
    monkeypatch.setattr(preflight, "execute_suite", lambda *args: pytest.fail("pytest started with unverified checkout"))
    for args in (["--check-only"], ["--suite", "full"]):
        code, report, _ = invoke(capsys, (root, fixture), args)
        assert code == 2
        assert report["fixture"]["verified_files"] == 1
        assert report["fixture"]["status"] == status
        assert report["status"] == ("incomplete" if args == ["--check-only"] else "blocked")
        assert report["pytest"]["status"] == "not_run"


@pytest.mark.parametrize("passes", [True, False])
def test_focused_runs_real_pytest_with_private_state_and_preserves_exit_code(repo, capsys, monkeypatch, passes):
    root, _ = repo
    monkeypatch.setitem(preflight.GROUPS, "preflight", ["tests/unit/test_example.py"])
    (root / "tests/unit/test_example.py").write_text('''import os
from pathlib import Path

def test_isolated_run():
    state = Path(os.environ["HERMES_FEISHU_CARD_STATE_DIR"])
    assert state.is_dir()
    if os.name != "nt":
        assert state.stat().st_mode & 0o777 == 0o700
    assert os.environ.get("HERMES_HOME") != "/private/production-hermes"
    assert "FEISHU_APP_SECRET" not in os.environ
    assert %r
''' % passes)
    code, report, stderr = invoke(capsys, repo, ["--suite", "focused", "--module", "preflight"], missing=True)
    assert code == (0 if passes else 1)
    assert report["pytest"]["exit_code"] == code
    assert report["pytest"]["counts"]["tests"] == 1
    assert report["pytest"]["counts"]["failures"] == (0 if passes else 1)
    assert report["fixture"]["status"] == "missing"
    assert report["status"] == ("partial" if passes else "failed")
    assert report["state_dir"]["status"] == "private"
    log = Path(stderr.strip().split("private local log: ")[-1])
    assert log.is_file()
    if os.name != "nt":
        assert log.stat().st_mode & 0o777 == 0o600
        assert log.parent.stat().st_mode & 0o777 == 0o700


def test_full_runs_existing_pytest_then_diff_gate(repo, capsys):
    root, _ = repo
    (root / "tests/unit/test_example.py").write_text("def test_example():\n    assert True\n")
    code, report, _ = invoke(capsys, repo, ["--suite", "full"])
    assert code == 0
    assert report["pytest"]["counts"]["tests"] == 1
    assert report["diff_check"]["status"] == "passed"
    assert report["status"] == "passed"


def test_wrong_cwd_never_executes_tests(repo, capsys, monkeypatch):
    root, _ = repo
    monkeypatch.setattr(preflight, "execute_suite", lambda *args: pytest.fail("wrong repository ran tests"))
    assert preflight.main(["--suite", "full"], root=root, cwd=root.parent) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["reason"] == "wrong_repository"


def test_changes_include_new_tests_and_unmapped_changes_do_not_imply_full(repo):
    root, _ = repo
    (root / "tests/unit/test_added.py").write_text("def test_ok(): pass\n")
    paths = preflight.changed_paths(root, "HEAD")
    assert "tests/unit/test_added.py" in paths
    targets, groups, unknown = preflight.select_targets(paths, [])
    assert targets == ["tests/unit/test_added.py"]
    assert not groups and not unknown
    targets, groups, unknown = preflight.select_targets(["private-notes.txt"], [])
    assert not targets and unknown == 1


def test_installer_focus_requires_verified_fixture(repo, capsys, monkeypatch):
    root, _ = repo
    monkeypatch.setitem(preflight.GROUPS, "install", ["tests/unit/test_fixture.py"])
    (root / "tests/unit/test_fixture.py").write_text('fixture = "HFC_FIXED_TAG_SOURCE_ROOT"\n')
    code, report, _ = invoke(capsys, repo, ["--suite", "focused", "--module", "install"], missing=True)
    assert code == 2
    assert report["reason"] == "fixed_fixture_required"
    assert report["pytest"]["status"] == "not_run"


def test_full_gate_reports_whitespace_failure_after_real_pytest_success(repo, capsys):
    root, _ = repo
    (root / "tests/unit/test_example.py").write_text("def test_example():\n    assert True\n")
    (root / "hermes_feishu_card/__init__.py").write_text('__version__ = "0.0.0"  \n')
    code, report, _ = invoke(capsys, repo, ["--suite", "full"])
    assert code != 0
    assert report["status"] == "failed"
    assert report["pytest"]["status"] == "passed"
    assert report["diff_check"]["status"] == "failed"


def test_preflight_own_tests_do_not_require_real_hermes_fixture():
    assert preflight.needs_fixture(preflight.ROOT, ["tests/unit/test_preflight.py"]) is False
    assert preflight.needs_fixture(preflight.ROOT, ["tests/unit/test_patcher.py"]) is True


def test_child_environment_cannot_resolve_inherited_production_targets(tmp_path):
    private = tmp_path / "private-run"
    private.mkdir()
    production = tmp_path / "production-canary-never-created"
    original = dict(os.environ, HERMES_HOME=str(production), HERMES_DIR=str(production), HFC_HERMES_DIR=str(production),
                    HERMES_AGENT_ROOT=str(production), HFC_CONFIG=str(production / "config.yaml"),
                    HFC_ENV_FILE=str(production / ".env"), HERMES_CRON_AUTO_DELIVER_CHAT_ID="PRIVATE_CHAT",
                    HFC_INSTALL_SPEC="PRIVATE_INSTALL_TARGET", FEISHU_APP_SECRET="PRIVATE_SECRET")
    proxies = {key: "http://PRIVATE_PROXY.invalid:7897" for key in (
        "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
        "http_proxy", "https_proxy", "all_proxy", "no_proxy")}
    original.update(proxies)
    env = preflight.child_environment(original, private, tmp_path / "fixed-source")
    assert not proxies.keys() & env.keys()
    assert all(original[key] == value for key, value in proxies.items())
    # Exercise the consumers that choose a writable source/config, without
    # opening the canary or invoking install/process/maintenance operations.
    probe = subprocess.run([sys.executable, "-c", '''
import json, os
from types import SimpleNamespace
from hermes_feishu_card.config import resolve_operations_hermes_root
from hermes_feishu_card.cli import _configured_lifecycle_hermes_root
from pathlib import Path
args = SimpleNamespace(config=str(Path.home() / ".hermes_feishu_card/config.yaml"), hermes_dir=None, env_file=None)
print(json.dumps({"operations": str(resolve_operations_hermes_root()),
                  "lifecycle": _configured_lifecycle_hermes_root(args),
                  "home": str(Path.home())}))
'''], cwd=preflight.ROOT, env=env, capture_output=True, text=True, check=True)
    targets = json.loads(probe.stdout)
    assert targets.pop("lifecycle") is None
    for value in targets.values():
        assert value is not None and Path(value).is_relative_to(private)
    assert not {"HERMES_HOME", "HERMES_DIR", "HFC_CONFIG", "HFC_ENV_FILE"}.intersection(env)
    assert all(value != "PRIVATE_CHAT" and value != "PRIVATE_INSTALL_TARGET" and value != "PRIVATE_SECRET"
               for value in env.values())
    assert original["HERMES_DIR"] == str(production)
    assert not production.exists()


def test_private_suite_state_resolves_macos_temporary_directory_alias(repo, capsys, monkeypatch, tmp_path):
    if os.name == "nt":
        pytest.skip("POSIX temporary directory alias")
    root, _ = repo
    physical = tmp_path / "physical"
    physical.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(physical, target_is_directory=True)
    original = preflight.tempfile.mkdtemp
    monkeypatch.setattr(preflight.tempfile, "mkdtemp", lambda **kw: original(dir=alias, **kw))
    (root / "tests/unit/test_example.py").write_text('''import os
from pathlib import Path
def test_state_has_no_symlink_ancestors():
    state = Path(os.environ["HERMES_FEISHU_CARD_STATE_DIR"])
    assert all(not parent.is_symlink() for parent in (state, *state.parents))
''')
    code, report, _ = invoke(capsys, repo, ["--suite", "full"])
    assert code == 0
    assert report["pytest"]["status"] == "passed"


def _commit_all(root, message):
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", message], cwd=root, check=True)


def test_focused_base_gate_checks_committed_whitespace_not_only_worktree(repo, capsys):
    root, _ = repo
    test = root / "tests/unit/test_example.py"
    test.write_text("def test_example():\n    assert True\n")
    _commit_all(root, "clean baseline")
    base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    test.write_text("def test_example():\n    assert True  \n")
    _commit_all(root, "committed whitespace")
    code, report, _ = invoke(capsys, repo, ["--suite", "focused", "--base", base])
    assert code != 0
    assert report["status"] == "failed"
    assert report["pytest"]["status"] == "passed"
    assert report["diff_check"]["status"] == "failed"


def test_deleted_runtime_source_cannot_disappear_from_focused_selection(repo, capsys):
    root, _ = repo
    source = root / "hermes_feishu_card/render.py"
    source.write_text("VALUE = 1\n")
    _commit_all(root, "runtime source")
    source.unlink()
    (root / "tests/unit/test_example.py").write_text("def test_example():\n    assert True\n")
    code, report, _ = invoke(capsys, repo, ["--suite", "focused"])
    # The real project's render/session matrix would run. This minimal fixture
    # lacks it, so fail as incomplete rather than passing the unrelated test.
    assert code == 2
    assert report["selection"]["modules"] == ["render"]
    assert report["reason"] == "selected_test_missing"
    assert report["pytest"]["status"] == "not_run"


def test_deleted_test_requires_a_replacement_matrix_instead_of_silent_omission(repo, capsys):
    root, _ = repo
    removed = root / "tests/unit/test_removed.py"
    removed.write_text("def test_removed():\n    assert True\n")
    _commit_all(root, "test to remove")
    removed.unlink()
    (root / "tests/unit/test_example.py").write_text("def test_example():\n    assert True\n")
    code, report, _ = invoke(capsys, repo, ["--suite", "focused"])
    assert code == 2
    assert report["pytest"]["status"] == "not_run"


def test_maintenance_evidence_change_selects_proof_and_cross_layer_stop_contracts():
    targets, groups, unknown = preflight.select_targets(
        ["hermes_feishu_card/maintenance_evidence.py"], []
    )
    assert not unknown
    assert set(groups) == {"operations", "ownership"}
    assert {
        "tests/unit/test_maintenance_evidence.py",
        "tests/unit/test_runtime_ownership.py",
        "tests/integration/test_maintenance_runner.py",
    } <= set(targets)


def test_lifecycle_state_change_selects_server_and_flush_consumers():
    targets, groups, unknown = preflight.select_targets(
        ["hermes_feishu_card/lifecycle.py"], []
    )
    assert not unknown
    assert set(groups) == {"process", "runtime", "render"}
    assert {"tests/unit/test_lifecycle.py", "tests/unit/test_flush.py",
            "tests/integration/test_server.py"} <= set(targets)


def test_shared_bound_io_change_selects_all_three_transaction_consumers():
    targets, groups, unknown = preflight.select_targets(
        ["hermes_feishu_card/install/posix_transaction.py"], []
    )
    assert not unknown
    assert set(groups) == {"install_transactions", "install", "diagnostics"}
    assert {"tests/unit/test_bound_recovery_io.py", "tests/unit/test_recovery.py", "tests/unit/test_integrity.py",
            "tests/integration/test_cli_install.py",
            "tests/integration/test_cli_integrity.py"} <= set(targets)
