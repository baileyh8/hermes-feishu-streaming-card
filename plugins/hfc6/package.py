"""Create or independently re-check the two native Feishu release assets."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import tomllib

from build import ROOT, VERSION, build
from verify import bundle


def release(action: str, tag: str, feishu: Path, output: Path) -> None:
    with (ROOT / "pyproject.toml").open("rb") as metadata:
        version = tomllib.load(metadata)["project"]["version"]
    if version != VERSION or tag != f"v{VERSION}":
        raise ValueError("Release tag, plugin and project versions must agree")
    if action not in {"build", "validate"}:
        raise ValueError("Unknown release action")
    with TemporaryDirectory() as scratch:
        plugin = Path(scratch) / "hfc-feishu"
        build(feishu, plugin)
        payload = bundle(plugin)
    name = f"hfc-feishu-{tag}.zip"
    digest = hashlib.sha256(payload).hexdigest()
    assets = {name: payload, name + ".sha256": f"{digest}  {name}\n".encode("ascii")}
    if action == "build":
        output.mkdir(exist_ok=False)
        for filename, data in assets.items():
            with (output / filename).open("xb") as dest:
                dest.write(data)
    # A self-consistent checksum alone does not prove the uploaded ZIP came
    # from this tag. Rebuild from the pinned inputs in the validation job.
    if not stat.S_ISDIR(output.lstat().st_mode) or {p.name for p in output.iterdir()} != set(assets):
        raise ValueError("Expected exactly the native plugin ZIP and its checksum")
    for filename, data in assets.items():
        file = output / filename
        if not stat.S_ISREG(file.lstat().st_mode) or file.read_bytes() != data:
            raise ValueError(f"Release asset differs from pinned build: {filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "validate"))
    parser.add_argument("--tag", default=f"v{VERSION}")
    parser.add_argument("--feishu", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    release(args.action, args.tag, args.feishu, args.output)
