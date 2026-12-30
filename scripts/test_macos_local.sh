#!/usr/bin/env bash
# Run only in a reviewed checkout. No listener, credentials, uploads or Git writes.
set -euo pipefail
umask 022
[[ "$(uname -s)" == Darwin && "$#" == 1 && "$1" == /* && ! -e "$1" ]]
cd "$(dirname "$0")/.."
py="${HFC_PYTHON312:?absolute path to Python 3.12 with test dependencies}"
archive_py="${HFC_PYTHON39:?absolute path to Python 3.9 with pytest}"
fixture="${HFC_FIXED_TAG_SOURCE_ROOT:?verified Hermes fixed tag required}"
sha=$(git rev-parse HEAD)
clean() {
  [[ "$(git rev-parse HEAD)" == "$sha" ]]
  local dirty missing
  dirty=$(git status --porcelain --untracked-files=normal)
  [[ -z "$dirty" ]]
  [[ "$(/usr/bin/git -C "$fixture" rev-parse HEAD)" == 3c27eb6234bf91b8ceee9e9071591b31e9b148cb ]]
  dirty=$(/usr/bin/git -C "$fixture" status --porcelain)
  [[ -z "$dirty" ]]
  missing=$(/usr/bin/git -C "$fixture" rev-list --objects --missing=print HEAD | sed -n '/^?/p')
  [[ -z "$missing" ]]
}
clean
"$py" -c 'import sys; assert sys.version_info[:2] == (3,12)'
"$archive_py" -c 'import sys; assert sys.version_info[:2] == (3,9)'
mkdir -m 700 "$1"
# macOS inherits the parent directory group, including wheel below /private/tmp.
chgrp "$(id -g)" "$1"
mkdir "$1/home" "$1/work" "$1/tmp" "$1/results"
export HOME="$1/home" TMPDIR="$1/tmp" PYTHONDONTWRITEBYTECODE=1
export HFC_ARCHIVE_EVIDENCE_DIR="$1/results" HFC_ARCHIVE_ROOT_TEST=0
printf '%s\n' "$sha" >"$1/results/commit.txt"
"$archive_py" -c 'import sys; print("%d.%d" % sys.version_info[:2])' >"$1/results/archive-python.txt"
tar --version >"$1/results/tar-version.txt"
"$archive_py" -m pytest -q -p no:cacheprovider tests/unit/test_release_archives.py \
  --basetemp "$1/archive" --junitxml "$1/results/archive.xml" | tee "$1/results/archive.log"
unset HFC_ARCHIVE_EVIDENCE_DIR HFC_ARCHIVE_ROOT_TEST
for offset in 0 2 4 6 8; do
  "$py" -m tools.ci_run --group macos --shards 10 --workers 2 --offset "$offset" \
    --results "$1/results" --scratch "$1/work"
done
clean
"$py" -m tools.ci_shard "$1/results" --group macos --count 10 --python-version 3.12 --platform darwin
"$py" -m tools.ci_local_macos seal "$1/results"
"$py" -m tools.ci_local_macos check "$1/results/receipt.json"
