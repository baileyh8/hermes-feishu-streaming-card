"""Bounded, typed display facts. A retry stores no tool arguments, replies or thinking."""
from __future__ import annotations

from dataclasses import dataclass
import json
import re

MAX_STEPS = 128
MAX_FACT_BYTES = 16384
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,71}")
_LABEL = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_./:+-]{0,191}")
_SECRET = re.compile(r"(?:^|[/.:])(?:sk[-_]|gh[pousr]_|xox[baprs]-|eyJ[A-Za-z0-9_-]+\.)", re.I)


def label(value: object, *, tool: bool = False) -> str:
    pattern = _NAME if tool else _LABEL
    if (type(value) is str and pattern.fullmatch(value) and "://" not in value
            and not _SECRET.search(value)):
        return value
    return ""


def _count(value: object) -> bool:
    return value is None or type(value) is int and 0 <= value < 2**63


@dataclass(frozen=True, repr=False)
class Step:
    name: str
    status: str
    duration_ms: int | None = None
    started: float | None = None  # live only
    detail: str = ""


@dataclass(frozen=True, repr=False)
class Facts:
    tools: tuple[Step, ...] = ()
    model: str = ""
    provider: str = ""
    input_tokens: int | None = None
    output_tokens: int | None = None
    used: int | None = None
    limit: int | None = None
    thinking: str = ""  # never serializable
    live_summary: bool = False
    overflow: bool = False
    rate: float | None = None
    basis: str = ""
    quota: str = ""

    def dump(self) -> bytes:
        if (self.thinking or self.live_summary or self.model != label(self.model) or self.provider != label(self.provider)
                or not all(_count(n) for n in (self.input_tokens, self.output_tokens, self.used, self.limit))
                or (self.input_tokens is None) != (self.output_tokens is None)
                or len(self.tools) > MAX_STEPS):
            raise ValueError("invalid final metrics")
        if (type(self.overflow) is not bool
                or (self.rate is None and self.basis != "")
                or self.rate is not None and (type(self.rate) not in (float, int)
                    or not 0 < self.rate < 1_000_000 or self.basis not in ("request", "decode"))
                or not isinstance(self.quota, str)
                or self.quota and not re.fullmatch(r"(?:limit|5h|weekly) (?:100|[0-9]{1,2})%(?: · weekly (?:100|[0-9]{1,2})%)?", self.quota)):
            raise ValueError("invalid usage")
        rows = []
        for step in self.tools:
            if (step.started is not None or not step.name or step.name != label(step.name, tool=True)
                    or step.status not in ("running", "success", "failed", "cancelled")
                    or not _count(step.duration_ms)):
                raise ValueError("invalid final tool")
            if not isinstance(step.detail, str) or step.detail and not re.fullmatch(
                    r"(?:已选拒绝|后台|超时|权限不足|文件不存在|连接失败|已拒绝|[0-9]{1,7} 行|上限 [0-9]{1,7})(?: · (?:超时|权限不足|文件不存在|连接失败|已拒绝|上限 [0-9]{1,7})){0,2}", step.detail):
                raise ValueError("invalid detail")
            row = [step.name, step.status, step.duration_ms]
            if step.detail:
                row.append(step.detail)
            rows.append(row)
        values = [self.model, self.provider, self.input_tokens, self.output_tokens, self.used, self.limit, rows]
        if self.overflow or self.rate is not None or self.quota:
            values.append([self.overflow, self.rate, self.basis, self.quota])
        data = json.dumps(values, separators=(",", ":")).encode("ascii")
        if len(data) > MAX_FACT_BYTES:
            raise ValueError("oversized display stamp")
        return data

    @classmethod
    def load(cls, data: bytes) -> Facts | None:
        if type(data) is not bytes or not 0 < len(data) <= MAX_FACT_BYTES:
            return None
        try:
            model, provider, prompt, output, used, limit, rows, *extra = json.loads(data)
            overflow, rate, basis, quota = extra[0] if extra else (False, None, "", "")
            if type(rows) is not list or len(rows) > MAX_STEPS:
                return None
            if any(type(row) is not list or len(row) not in (3, 4) for row in rows):
                return None
            tools = tuple(Step(*row[:3], detail=row[3] if len(row) == 4 else "") for row in rows)
            result = cls(tools, model, provider, prompt, output, used, limit, overflow=overflow,
                         rate=rate, basis=basis, quota=quota)
            # Revalidate types and reject alternate encodings, trailing data or unknown fields.
            return result if result.dump() == data else None
        except (ValueError, TypeError, RecursionError, OverflowError):
            return None
