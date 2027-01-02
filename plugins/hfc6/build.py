"""Stage a directory plugin from pinned, read-only inputs. Never install it."""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VERSION = "6.3.1"
UPSTREAM = "d03e252e8e5a3f6d0ab5816e1023a74f5b91f2e5"
PIN = "e0e0645874f336c933393d0119c5325ae179c397f7ca2f84b019033a74a21f28"
V5 = "d4cc7adf7dd0c2931bea0c3ba4bc217630fbdb1f"  # v5.0.42
DISPLAY_PIN = "08d8bf633a41e61c214df79db6149d73cf22215af24324f8b7d0ef7bebb22fd8"
PRESENTATION = tuple(name + ".py" for name in (
    "approval_receipts", "approval_rule_hints", "card_limits", "card_segmentation", "cardkit", "delivery",
    "card_timeline", "card_view", "config_rules", "content_plan", "display_redaction",
    "display_segments", "emoji_theme", "events", "message_navigation", "native_handoff", "native_tables",
    "observations", "presentation", "process_activity", "render", "render_options",
    "session", "status", "subscription_usage", "text", "turn_metrics",
))


def display_files() -> dict[str, bytes]:
    """Read the released renderer without switching branches or importing a V5 installation."""
    paths = ["hermes_feishu_card/" + name for name in PRESENTATION]
    try:
        archive = subprocess.run(
            ["git", "-C", str(ROOT), "archive", "--format=tar", V5, "--", *paths],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise ValueError("Missing V5.0.42 source. Run git fetch origin tag v5.0.42") from exc
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as source:
        files = {}
        for path, name in zip(paths, PRESENTATION, strict=True):
            item = source.getmember(path)
            if not item.isfile():
                raise ValueError("Invalid display source: " + path)
            reader = source.extractfile(item)
            if reader is None:
                raise ValueError("Missing display source: " + path)
            files[name] = reader.read()
    checksum = hashlib.sha256()
    for name, data in sorted(files.items()):
        checksum.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    if checksum.hexdigest() != DISPLAY_PIN:
        raise ValueError("Expected the unmodified V5.0.42 renderer")
    return files


def upstream_files(source: Path) -> dict[str, bytes]:
    # Read once, validate and package the same bytes. No .env, __pycache__,
    # installed catalog stamps, local settings or test fixtures are shipped.
    paths = [*source.glob("*.py"), *(source / "cards").glob("*.py"),
             source / "LICENSE", source / "plugin.yaml"]
    files = {p.relative_to(source).as_posix(): p.read_bytes() for p in paths}
    checksum = hashlib.sha256()
    for name, data in sorted(files.items()):
        checksum.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    if checksum.hexdigest() != PIN:
        raise ValueError("Expected the unmodified Feishu 2.2.5 runtime at " + UPSTREAM)
    return files


def build(source: Path, output: Path) -> None:
    if output.name != "hfc-feishu":
        raise ValueError("Output must be a new directory named hfc-feishu")
    files = upstream_files(source)
    display = display_files()
    # Keep the upstream capability and env declarations, without advertising
    # the HFC plugin as an official release.
    original = files.pop("plugin.yaml").decode()
    # Host admission checks the APIs we use in register(), independent of release numbers.
    manifest = f"""name: hfc-feishu
label: HFC 6.3 · Feishu
version: {VERSION}
kind: platform
description: HFC streaming cards based on NousResearch Feishu 2.2.5.
""" + original[original.index("provides_tools:"):]
    manifest = manifest.replace("provides_hooks: []", (
        "provides_hooks: [pre_llm_call, post_api_request, on_tool_start, post_tool_call, on_stream_delta]"))
    output.mkdir(mode=0o700, exist_ok=False)
    (output / "plugin.yaml").write_text(manifest, encoding="utf-8")
    (output / "UPSTREAM.txt").write_text(
        f"https://github.com/NousResearch/hermes-official-plugins/tree/{UPSTREAM}/feishu\n"
        f"Feishu 2.2.5, unmodified modules in upstream/, MIT. Runtime digest {PIN}\n"
        f"HFC V5.0.42 display/ from {V5}. Display digest {DISPLAY_PIN}\n",
        encoding="utf-8",
    )
    for name, payload in files.items():
        target = output / "upstream" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    (output / "LICENSE").write_bytes((ROOT / "LICENSE").read_bytes())
    ui = output / "display"
    ui.mkdir()
    (ui / "__init__.py").touch()
    for name, payload in display.items():
        (ui / name).write_bytes(payload)
    for name in ("__init__.py", "adapter.py", "appearance.py", "capabilities.py", "delivery.py",
                 "host.py", "recovery.py", "facts.py", "observations.py", "wire.py", "receipts.py", "single_line.py", "settings.py",
                 "forms.py", "management.py", "motion.py", "attachments.py", "preview.py",
                 "cron_delivery.py", "cron_receipts.py", "cron_queue_scope.py"):
        (output / name).write_bytes((HERE / "plugin" / name).read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
