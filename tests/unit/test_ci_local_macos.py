"""The desktop CI handoff must never stand in for a different source or an incomplete run."""
import json
from pathlib import Path

import pytest
import yaml

from tools import ci_local_macos as mac
from tools.ci_shard import digest

SHA = "a" * 40
ROOT = Path(__file__).resolve().parents[2]


def results():
    names = [f"tests/example.py::test_private[{i}]" for i in range(25)]
    return [{"commit": SHA, "index": i, "count": 10, "profile": "full", "python": "3.12",
                 "platform": "darwin", "selected": names[i::10], "completed": names[i::10],
                 "exit_code": 0, "collection_count": len(names), "collection_sha256": digest(names),
                 "diagnostic": "private-local-path"} for i in range(10)]


def test_local_receipt_rechecks_each_shard_without_echoing_local_details():
    body = mac.seal(results(), SHA, mac.CASES)
    assert "private" not in json.dumps(body)
    assert mac.check(body, SHA)["tests"] == 25
    body["archives"][0]["commit"] = "b" * 40
    with pytest.raises(ValueError):
        mac.check(body, SHA)
    with pytest.raises(ValueError):
        mac.check(body, "b" * 40)


@pytest.mark.parametrize("damage", ["missing", "failed", "wrong-source", "py", "os",
                                    "partial", "duplicate", "archive", "profile", "suite"])
def test_reject_bad_local_evidence_on_both_sides(damage):
    for after in (False, True):
        reports = results()
        cases = list(mac.CASES)
        if after:
            body = mac.seal(reports, SHA, cases)
            reports = body["shards"]
            cases = body["archives"]
        if damage == "missing":
            reports.pop()
        elif damage == "failed":
            reports[0]["exit_code"] = 1
        elif damage == "partial":
            reports[0]["completed"] = []
        elif damage == "duplicate":
            reports[0] = reports[1]
        elif damage == "archive":
            cases.pop()
        elif damage == "suite":
            reports[0]["collection_sha256"] = "0" * 64
        else:
            field = {"profile": "profile", "wrong-source": "commit", "py": "python", "os": "platform"}[damage]
            for report in reports:
                report[field] = "wrong"
        with pytest.raises(ValueError):
            mac.check(body, SHA) if after else mac.seal(reports, SHA, cases)


def test_local_path_is_opt_in_with_required_github_verification():
    jobs = yaml.safe_load((ROOT / ".github/workflows/tests.yml").read_text())["jobs"]
    assert "HFC-macOS: local" in str(jobs["plan"])
    assert "macos_local" in jobs["macos-shards"]["if"]
    gate = jobs["pytest-macos"]
    assert "tools.ci_local_macos check" in str(gate)
    assert "refs/notes/hfc-macos/" in str(gate)
    assert "tools.ci_shard" in str(gate)
    assert "continue-on-error" not in str(gate)
    script = (ROOT / "scripts/test_macos_local.sh").read_text()
    for required in ("tools.ci_run", "--shards 10", "tools.ci_shard", "/usr/bin/git",
                     "tests/unit/test_release_archives.py", "HFC_ARCHIVE_EVIDENCE_DIR"):
        assert required in script


def test_archive_evidence_must_belong_to_same_commit_and_preserve_directories(tmp_path):
    (tmp_path / "commit.txt").write_text(SHA + "\n")
    (tmp_path / "archive-python.txt").write_text("3.9\n")
    for case in mac.CASES:
        before = {"mode": 0o1777 if "1777" in case else 0o700, "inode": 1}
        record = {"root": False, "platform": "darwin", "preserve": "-p1-" in case,
                  "destination_before": before, "destination_after": before,
                  "negative_before": before, "negative_after": {"mode": 0o755},
                  "sentinels_unchanged": True}
        (tmp_path / case).write_text(json.dumps(record))
    assert mac.archives(tmp_path, SHA) == mac.CASES
    with pytest.raises(ValueError):
        mac.archives(tmp_path, "b" * 40)
    record["sentinels_unchanged"] = False
    (tmp_path / case).write_text(json.dumps(record))
    with pytest.raises(ValueError):
        mac.archives(tmp_path, SHA)
