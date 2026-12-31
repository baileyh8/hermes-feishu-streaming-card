"""Print the effective V5 display subset from stdin. No host or SDK required."""
from __future__ import annotations

import argparse
import json
import sys

from .settings import preview_v5


def main():
    import yaml

    parser = argparse.ArgumentParser(description="Preview a V5 card configuration on stdin")
    for flag in ("profile", "app", "chat"):
        parser.add_argument("--" + flag, default="")
    parser.add_argument("--kind", choices=("group", "p2p"), default="")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(262145)
        if len(raw) > 262144:
            raise ValueError
        data = yaml.safe_load(raw)
        if not isinstance(data, dict):
            raise ValueError
        result = preview_v5(data, **vars(args))
        result["card"] = {k: v for k, v in result["card"].items() if not k.startswith("_")}
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, TypeError, AttributeError, RecursionError, yaml.YAMLError):
        parser.exit(2, "无法预览，请检查 V5 配置格式、大小和机器人映射。\n")


if __name__ == "__main__":
    main()
