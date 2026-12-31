"""Project one observed Feishu snapshot through the released V5 task layout.

The sessions here live only for the duration of a render. They never own a
message, wait for input, call a tool or authorize an action.
"""
from __future__ import annotations

from dataclasses import dataclass
import html
import json
import re
import time
from typing import Any, Literal

from .display.card_limits import SAFE_CARD_JSON_BYTES, CardLimitExceeded, serialize_card_for_delivery
from .display.config_rules import expand_reading_preset
from .display.events import SidecarEvent
from .display.render import (
    CARD_QUOTE_SUMMARY_MAX_CHARS,
    mask_approval_scope,
    render_card_result,
    render_legacy_interaction_callback_card,
)
from .display.render_options import card_render_options
from .display.session import CardSession, InteractionOption, InteractionState
from .display.text import normalize_stream_text
from .facts import Facts
from .display.config_rules import merge_card_config
from .single_line import apply as apply_single_line

# Match the existing task profile. No access to a live sidecar's private config.
TITLE = "Hermes Agent"
OPTIONS = card_render_options(expand_reading_preset({"reading_preset": "task", "timeline_expanded": False}))
FOOTER = ("duration", "model", "input_tokens", "output_tokens", "context", "subscription_usage")
ACTIONS = {
    "approve_once": ("once", "允许一次", "primary"),
    "approve_session": ("session", "本会话允许", "default"),
    "approve_always": ("always", "始终允许", "default"),
    "deny": ("deny", "拒绝", "danger"),
}


def _plain_summary(text: str) -> str:
    # Feishu shows config.summary as plain text in the conversation and topic
    # lists. Unwrap paired bold markers before clipping. Keep literal operators,
    # escapes and identifiers; never rewrite the actual answer or approval.
    text = " ".join(normalize_stream_text(text).split())
    text = re.sub(r"(?<![\\*])\*\*(?=[^\s*])([^*]+?)(?<!\s)\*\*(?!\*)", r"\1", text)
    if len(text) > CARD_QUOTE_SUMMARY_MAX_CHARS:
        return text[:CARD_QUOTE_SUMMARY_MAX_CHARS - 1].rstrip() + "…"
    return text


def _project_facts(session: CardSession, info: Facts, *, live: bool, now: float) -> None:
    # V5 assigns tool ordinals on first sight. A synthetic local ordinal is
    # sufficient here. Native request/call ids never reach the card or receipt.
    for number, tool in enumerate(info.tools, 1):
        key = str(number)
        data = {"tool_id": key, "call_id": key, "name": tool.name, "status": tool.status,
                "duration_ms": tool.duration_ms, "detail": tool.detail}
        session.apply(SidecarEvent("1.0", "tool.updated", "", "", "", "feishu",
                                   number, tool.started or now, data))
    if live:
        # This optional preview is plain text. Do not allow a model fragment
        # (including a split tag) to mention a room, restyle it or mask a link.
        thinking = re.sub(r"[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]", "",
                          normalize_stream_text(info.thinking))
        session.thinking_text = re.sub(r"([\\\[\]()])", r"\\\1", html.escape(thinking, quote=False))
        return
    session.timeline.complete()
    session.model = info.model or "Unknown"
    session.provider = info.provider
    if info.input_tokens is not None and info.output_tokens is not None:
        session.tokens = {"input_tokens": info.input_tokens, "output_tokens": info.output_tokens}
        if info.rate:
            session.tokens.update(output_tps=info.rate, rate_basis=info.basis)
    if info.quota:
        session.subscription_usage = info.quota
    if info.used is not None:
        session.context["used_tokens"] = info.used
        if info.limit:
            session.context["max_tokens"] = info.limit


def render(text: str, *, phase: Literal["stream", "final", "preface"] = "final",
           seconds: int = 0, original_summary: bool = False, info: Facts | None = None,
           single_line: bool = False, mist: bool = False, _replay_a7: bool = False,
           _replay_a8: bool = False, style: dict | None = None) -> str | None:
    live = phase == "stream"
    style = style or {}
    split = phase == "final" and style.get("over_limit") == "segmented"
    layout = style.get("layout")
    if layout:
        single_line, mist = layout == "single_line", layout == "mist"
    activity = bool(live and info and (info.tools or info.thinking.strip()))
    if (not text.strip() and not activity) or len(text) > SAFE_CARD_JSON_BYTES * (5 if split else 1):
        return None
    now = time.time()
    session = CardSession("", "", "", created_at=now - seconds, updated_at=now, duration=seconds)
    if info is not None and phase != "preface":
        _project_facts(session, info, live=live, now=now)
    # The native frame already includes the complete, redacted answer. Never
    # promote thinking into a missing answer, including on replay.
    session.answer_text = text
    session.status = ("streaming" if text else "thinking") if live else "completed"
    base = expand_reading_preset({"reading_preset": "task", "timeline_expanded": False})
    options = card_render_options(merge_card_config(base, style)) if style else OPTIONS
    if live and info and info.live_summary:
        options = dict(options, tool_activity="summary")
    fields = style.get("footer_fields", FOOTER)
    result = render_card_result(session, title=TITLE, footer_fields=fields,
                                mentions_enabled=False, **options)
    if (result.disposition != "card" and not (split and result.disposition == "segmented")
            or not result.primary_text and not activity or result.table_overflow and options["table_overflow_mode"] == "truncate"):
        return None
    card = result.card
    if phase != "stream" and not original_summary and "**" in text:
        card["config"]["summary"]["content"] = _plain_summary(text)
    if phase == "preface":
        # Hermes seals this *segment* before it shows the standalone prompt.
        # A permanent "已完成" or "等待审批" here would outlive that decision.
        card["header"] = {"template": "blue", "title": {"tag": "plain_text",
                                                        "content": TITLE + " · 状态更新"}}
    if single_line or mist:
        apply_single_line(card, seconds=seconds if "duration" in fields else 0, info=info, fields=fields, final=phase == "final",
                          mist=mist, replay_a7=_replay_a7, replay_a8=_replay_a8)
    if info and info.overflow:
        card["body"]["elements"].insert(-1, {"tag": "markdown", "text_size": "notation",
                                             "content": "工具调用超过 128 次，仅保留前 128 次的记录。"})
    try:
        first = serialize_card_for_delivery(card)
        if result.segments:
            # A batch stays internal. Only individual, validated objects go to Feishu.
            return json.dumps([first, *(serialize_card_for_delivery(c) for c in result.segments)],
                              ensure_ascii=False, separators=(",", ":"))
        return first
    except CardLimitExceeded:
        return None


@dataclass(frozen=True, repr=False)
class Review:
    description: str
    actions: tuple[str, ...]


def _literal(value: str) -> str:
    # As in V5, wrap ordinary Markdown on mobile and prevent injected links,
    # mentions or formatting from concealing part of a command.
    return re.sub(r"([\\`*_{}\[\]()#+.!|>\-])", r"\\\1", html.escape(mask_approval_scope(value), quote=False))


def _reason(command: str, description: str) -> str:
    # Hermes 1.0.4 tools/builtin/files/guards.py emits this one English
    # template even with a Chinese UI. Preserve any other or amended reason.
    if command.startswith(("<write to ", "write_file ")):
        targets = description.removeprefix("Write to protected agent-instruction file(s): ").partition(
            ". These files steer future agent behavior;")[0]
        if targets and description == (
            f"Write to protected agent-instruction file(s): {targets}. "
            "These files steer future agent behavior; approval is always "
            "required (not bypassed by auto-approve)."
        ):
            return (f"受保护的指令文件「{targets}」会影响智能体后续行为。"
                    "即使开启自动批准，每次写入也需要确认。")
    return description


def _audience(line: str) -> str:
    # Rewrite only the host's exact sentence. A platform ID isn't a display name.
    line, sep, hints = line.partition("\n")
    match = re.fullmatch(r"Who can answer: (.+), a listed approver or an admin\.", line)
    if match:
        line = f"可回应者：{match[1]}、列出的审批人或管理员。"
    line = re.sub(r"(?<=可回应者：)(?:ou|on)_[a-zA-Z0-9_-]+(?=、列出的审批人或管理员。$)", "本次请求的发起人", line)
    return line + sep + hints


def _deadline(line: str) -> str:
    match = re.fullmatch(r"If you don't answer within (\d+) (second|minute|hour)s? it will NOT run\.", line.strip())
    if not match:
        return line
    unit = {"second": "秒", "minute": "分钟", "hour": "小时"}[match[2]]
    return f"{match[1]} {unit}内未回应，操作不会执行。"


def _project(review: Review, *, decision: str = "", deadline: str = "") -> dict[str, Any]:
    options = [InteractionOption(ACTIONS[name][1], ACTIONS[name][0], ACTIONS[name][2])
               for name in review.actions]
    session = CardSession("", "", "")
    session.active_interaction = InteractionState(
        interaction_id="", kind="approval", prompt="需要授权后继续执行",
        description=review.description + ("\n\n" + deadline.strip() if deadline.strip() else ""),
        options=options, status="completed" if decision else "pending",
        choice=ACTIONS[decision][0] if decision else "",
        choice_label=ACTIONS[decision][1] if decision else "",
    )
    return render_legacy_interaction_callback_card(session, title=TITLE, presentation="task",
                                                   mentions_enabled=False)


def _buttons(obj: Any):
    if isinstance(obj, list):
        for element in obj:
            yield from _buttons(element)
    elif isinstance(obj, dict):
        if obj.get("tag") == "button":
            yield obj
        else:
            for child in obj.values():
                yield from _buttons(child)


def approval_view(prompt: Any, stock: dict, ident: int, *,
                  deadline: str = "", warning: str = "", audience: str = "") -> tuple[dict, Review] | None:
    """Style only known, complete prompts. The official button values are authoritative."""
    if (prompt is None or not isinstance(prompt.request_id, str) or not prompt.request_id.strip()
            or type(ident) is not int):
        return None
    kind = getattr(prompt, "kind", "command")
    if kind not in ("command", "file_write") or not isinstance(audience, str):
        return None
    command = prompt.command
    if not isinstance(command, str) or not command.strip():
        return None
    elements = stock.get("elements", [])
    if (not isinstance(elements, list) or len(elements) != 2 or not all(isinstance(e, dict) for e in elements)
            or elements[0].get("tag") != "markdown" or elements[0].get("content") != prompt.text
            or elements[1].get("tag") != "action"):
        return None
    original = list(_buttons(stock))
    if original != elements[1].get("actions") or any(not isinstance(b.get("value"), dict) for b in original):
        return None
    choices = [choice for _, choice, _ in prompt.actions]
    actions = tuple(b.get("value", {}).get("hermes_action") for b in original)
    if (not actions or any(not isinstance(a, str) or a not in ACTIONS for a in actions)
            or len(set(actions)) != len(actions) or "deny" not in actions
            or [ACTIONS[name][0] for name in actions] != choices
            or any(type(b["value"].get("approval_id")) is not int
                   or b["value"] != {"hermes_action": name, "approval_id": ident}
                   for name, b in zip(actions, original, strict=True))):
        return None
    if prompt.smart_denied and (not warning or not set(choices) <= {"once", "deny"}):
        return None
    reason = prompt.description or "需要确认执行权限"
    if not isinstance(reason, str) or len(command) + len(reason) > 12_000:
        return None
    label = "文件写入预览" if kind == "file_write" else "完整命令"
    scope = "**操作说明**\n" + _literal(_reason(command, reason))
    if audience:
        scope += "\n\n" + _literal(_audience(audience))
    scope += f"\n\n**{label}**\n" + _literal(command)
    if prompt.smart_denied:
        scope += "\n\n" + warning.strip()
    if len(json.dumps(scope, ensure_ascii=False).encode()) > 12_000:
        return None
    review = Review(scope, actions)
    card = _project(review, deadline=_deadline(deadline))
    buttons = list(_buttons(card))
    if [b.get("value", {}).get("choice") for b in buttons] != choices:
        return None
    for rendered, source in zip(buttons, original, strict=True):
        # Discard *all* sidecar callback keys, including the V5 token.
        rendered["value"] = dict(source["value"])
    try:
        serialize_card_for_delivery(card)
    except CardLimitExceeded:
        return None
    return card, review


def receipt_card(review: Review, action: str) -> dict | None:
    if action not in review.actions:
        return None
    card = _project(review, decision=action)
    if any(_buttons(card)):
        return None
    try:
        serialize_card_for_delivery(card)
    except CardLimitExceeded:
        return None
    return card


def closure(reason: str) -> str:
    """A terminal notification cannot establish that an answer was delivered."""
    color, title = {
        "handoff": ("blue", "长答转由飞书原生消息发送"),
        "cancelled": ("grey", "已取消"),
        "failure": ("red", "处理失败"),
    }.get(reason, ("grey", "预览已结束，未确认最终答复"))
    return serialize_card_for_delivery({
        "schema": "2.0", "config": {"update_multi": True, "summary": {"content": title}},
        "body": {"elements": [{"tag": "markdown", "content": f"<text_tag color='{color}'>{title}</text_tag>"}]},
    })
