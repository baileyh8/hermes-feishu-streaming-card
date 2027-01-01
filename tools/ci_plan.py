"""Select conservative regression scope from exact changes; release calls and unknowns stay full."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOW_RISK_GROUPS = {"docs", "render", "appearance", "quota", "config"}
DOC_FILES = {"README.md", "README.en.md", "CHANGELOG.md", "AGENTS.md", "TODO.md", "LICENSE"}
# The legacy wheel explicitly packages hermes_feishu_card*, not this directory.
NATIVE_PREFIX = "plugins/hfc6/"
NATIVE_TARGETS = {"tests/unit/test_ci_regression.py"}


def _docs(path):
    return path.startswith("docs/") or path in DOC_FILES


def _regular_changed_file(path, root):
    if not isinstance(path, str):
        return False
    rel = Path(path)
    if rel.is_absolute() or ".." in rel.parts or rel.as_posix() != path:
        return False
    return (root / rel).is_file() and not any(
        (root / Path(*rel.parts[:n])).is_symlink()
        for n in range(1, len(rel.parts) + 1)
    )


def native_only(paths, root=ROOT):
    """Prove every non-doc change exists entirely in the native plugin tree.

    Unknown, deleted, symlinked, shared/build-metadata, and CI policy files
    are deliberately not candidates. Mixed native and compatibility is full.
    """
    if not paths or not all(_regular_changed_file(path, root) for path in paths):
        return False
    return (any(path.startswith(NATIVE_PREFIX) for path in paths)
            and all(_docs(path) or path.startswith(NATIVE_PREFIX) for path in paths))


def exact_changed_paths(event_name, event, root=ROOT):
    """Use only an immutable, ancestor base and the actual tested checkout."""
    try:
        if not isinstance(event, dict):
            return None
        if event_name == "pull_request":
            base = event["pull_request"]["base"]["sha"]
            after = None
        elif event_name == "push":
            if event.get("ref") != "refs/heads/main" or event.get("forced") is not False:
                return None
            base, after = event["before"], event["after"]
            if not isinstance(after, str) or not re.fullmatch(r"[0-9a-f]{40}", after):
                return None
        else:
            return None
        if not isinstance(base, str) or not re.fullmatch(r"[0-9a-f]{40}", base) or base == "0" * 40:
            return None
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        if after is not None and (not isinstance(after, str) or after != head):
            return None
        if subprocess.run(["git", "merge-base", "--is-ancestor", base, head], cwd=root, check=False,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode != 0:
            return None
        diff = subprocess.check_output(["git", "diff", "--name-only", "--no-renames", "-z", base, head, "--"],
                                       cwd=root)
        return list(filter(None, diff.decode("utf-8", errors="strict").split("\0")))
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        return None


def select(paths, root=ROOT):
    if not paths or not all(_regular_changed_file(path, root) for path in paths):
        return "full", []
    routing = json.loads((root / "tools/preflight_routes.json").read_text())
    targets = set(routing["groups"]["docs"])
    groups = {"docs"}
    if native_only(paths, root):
        targets.update(NATIVE_TARGETS)
        if any(not (root / target).is_file() for target in targets):
            return "full", []
        return "focused", sorted(targets)
    for path in paths:
        if _docs(path):
            continue
        source_groups = set(routing["sources"].get(path, []))
        # A unit test belongs to every declared route that executes it. Recover
        # its scope only from those existing, explicit groups, never a filename
        # guess. A shared/high-risk test remains full even if a source mapping
        # names a smaller group; new/deleted/unmapped tests remain full.
        test_path = Path(path)
        if (test_path.parent.as_posix() == "tests/unit"
                and test_path.name.startswith("test_") and test_path.suffix == ".py"):
            if (root / test_path).is_symlink():
                return "full", []
            source_groups.update(group for group, group_targets in routing["groups"].items()
                                 if isinstance(group_targets, list) and path in group_targets)
        if not source_groups or not source_groups <= LOW_RISK_GROUPS or not (root / path).is_file():
            return "full", []
        groups.update(source_groups)
    for group in groups:
        targets.update(routing["groups"][group])
    # Deleted test files, routing drift and an unknown source fail back to full.
    if any(not (root / target).is_file() for target in targets):
        return "full", []
    return ("docs" if groups == {"docs"} else "focused"), sorted(targets)


def event_scope(event_name, paths, root=ROOT):
    if (not paths or event_name not in {"pull_request", "push"}
            or not all(_regular_changed_file(path, root) for path in paths)):
        return "full", [], "full-or-compatibility"
    native = native_only(paths, root)
    docs = all(_docs(path) for path in paths)
    # Keep existing PR routes; main skips legacy only for exact native/doc
    # scope. A shared or uncertain change still consumes the full matrix.
    if event_name == "pull_request" or native or docs:
        mode, targets = select(paths, root)
        if mode != "full":
            impact = "native-only" if native else "docs-only" if docs else "existing-focused"
            return mode, targets, impact
    return "full", [], "full-or-compatibility"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    mode, targets = "full", []
    impact = "full-or-compatibility"
    event_name = os.environ.get("GITHUB_EVENT_NAME")
    if not args.full and event_name in {"pull_request", "push"}:
        try:
            event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
            paths = exact_changed_paths(event_name, event)
        except (KeyError, OSError, ValueError, TypeError):
            paths = None
        mode, targets, impact = event_scope(event_name, paths)
    plan = {"schema": 1, "mode": mode, "targets": targets, "impact": impact}
    args.output.write_text(json.dumps(plan, indent=2) + "\n")
    versions = ["3.9", "3.10", "3.11", "3.12", "3.13", "3.14"] if mode == "full" else ["3.12"]
    slices = [0, 1, 2] if mode == "full" else ([0] if mode == "docs" else [0, 1])
    matrix = {"python-version": versions, "slice": slices}
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            output.write(f"mode={mode}\nimpact={impact}\npytest_matrix={json.dumps(matrix)}\n")
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            summary.write(f"Regression scope: {mode} ({impact}); selected test files: {len(targets)}\n")
    print(json.dumps({"mode": mode, "impact": impact, "matrix": matrix, "target_count": len(targets)}))


if __name__ == "__main__":
    main()
