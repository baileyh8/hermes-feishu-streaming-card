"""Verify the ten macOS shards before and after a maintainer's Git notes handoff."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from tools.ci_shard import digest, verify

CASES = sorted(f"extraction-darwin-root0-p{preserve}-{mode:o}.json"
               for preserve in (0, 1) for mode in (0o700, 0o1777))


def checked(reports, commit, cases):
    if sorted(cases) != CASES or any(r["profile"] != "full" for r in reports):
        raise ValueError("missing tar extraction evidence or unexpected profile")
    return verify(reports, 10, commit, "3.12", "darwin")


def archive_proof(commit):
    # Only publish the tested conditions. Filesystem identity stays on the Mac.
    return [{"case": name, "commit": commit, "python": "3.9", "platform": "darwin",
             "destination_unchanged": True, "sentinels_unchanged": True,
             "negative_control_changed": True} for name in CASES]


def seal(reports, commit, cases):
    checked(reports, commit, cases)
    # Never publish raw node IDs, JUnit, paths, user IDs or captured output.
    shards = []
    for report in reports:
        row = {k: report[k] for k in ("index", "count", "profile", "python", "platform",
                                      "commit", "exit_code", "collection_count")}
        for key in ("selected", "completed"):
            row[key] = sorted(hashlib.sha256(x.encode()).hexdigest() for x in report[key])
        shards.append(row)
    fingerprint = digest([node for s in shards for node in s["selected"]])
    for row in shards:
        row["collection_sha256"] = fingerprint
    return {"version": 1, "archives": archive_proof(commit), "shards": shards}


def check(body, commit):
    if body["version"] != 1 or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("invalid receipt or commit")
    for row in body["shards"]:
        if not all(re.fullmatch("[0-9a-f]{64}", node) for node in row["selected"]):
            raise ValueError("unexpected test identifier")
    if body["archives"] != archive_proof(commit):
        raise ValueError("invalid archive cases or source")
    return checked(body["shards"], commit, CASES)


def archives(folder, commit):
    if ((folder / "commit.txt").read_text().strip() != commit
            or (folder / "archive-python.txt").read_text().strip() != "3.9"):
        raise ValueError("unexpected archive source or Python")
    for name in CASES:
        record = json.loads((folder / name).read_text())
        if not (record["platform"] == "darwin" and record["root"] is False
                and record["preserve"] is ("-p1-" in name)
                and record["destination_before"] == record["destination_after"]
                and record["destination_before"]["mode"] == int(name.split("-")[-1].split(".")[0], 8)
                and record["sentinels_unchanged"] is True
                and record["negative_before"] != record["negative_after"]):
            raise ValueError("invalid macOS extraction evidence")
    return CASES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("seal", "check"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if args.operation == "seal":
        if sys.platform != "darwin" or sys.version_info[:2] != (3, 12):
            raise ValueError("macOS Python 3.12 required")
        reports = [json.loads(p.read_text()) for p in sorted(args.path.glob("macos-*.json"))]
        body = seal(reports, commit, archives(args.path, commit))
        check(body, commit)
        with (args.path / "receipt.json").open("x") as target:
            json.dump(body, target, separators=(",", ":"))
    else:
        if args.path.stat().st_size > 8_000_000:
            raise ValueError("oversized receipt")
        summary = check(json.loads(args.path.read_text()), commit)
        summary.pop("slowest_seconds", None)
        print(json.dumps(dict(summary, commit=commit, tar_cases=len(CASES))))


if __name__ == "__main__":
    main()
