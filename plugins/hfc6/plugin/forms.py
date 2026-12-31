"""V5 controls bound exclusively to an official Feishu clarify state."""
from __future__ import annotations

import json
import secrets
from threading import Lock
from types import SimpleNamespace
from weakref import ref

from . import host
from .appearance import _literal
from .display.card_limits import serialize_card_for_delivery
from .display.render import _legacy_form, _render_multi_select_form
from .display.session import InteractionOption, InteractionState


def answer(choices, form):
    if isinstance(form, SimpleNamespace):
        form = vars(form)
    if not isinstance(form, dict) or set(form) - {"hfc_multi", "hfc_other"}:
        return None
    indices, custom = form.get("hfc_multi", []), form.get("hfc_other", "")
    if (not isinstance(indices, list) or len(indices) > len(choices)
            or not isinstance(custom, str) or len(custom) > 2000
            or any(not isinstance(i, str) or i not in {str(k) for k in range(len(choices))} for i in indices)
            or len(set(indices)) != len(indices)):
        return None
    selected = [choice for i, choice in enumerate(choices) if str(i) in indices]
    if custom.strip() and custom.strip() not in selected:
        selected.append(custom.strip())
    return json.dumps(selected, ensure_ascii=False) if selected else None


def settled_form(state, line, template):
    question = state["question"].removesuffix('Reply "skip" to skip this question.').rstrip()
    line = line.replace("✅ answered: ", "已回答：", 1) if line.startswith("✅ answered: ") else line
    card = {"config": {"update_multi": True},
            "header": {"template": template, "title": {"tag": "plain_text", "content": "选择结果"}},
            "elements": [{"tag": "markdown", "content": _literal(question) + "\n\n" + _literal(line)}]}
    serialize_card_for_delivery(card)
    return card


def build_form(question, choices, ident, key, paused):
    def value(action):
        return {"hermes_clarify_action": action, "clarify_id": ident, "hfc_key": key}

    question = question.removesuffix('Reply "skip" to skip this question.').rstrip() + (
        '\n回复 skip 可跳过。' if question.endswith('Reply "skip" to skip this question.') else '')
    body = _literal(question) + "\n\n" + "\n".join(
        f"{n}. {_literal(text)}" for n, text in enumerate(choices, 1))
    elements = [{"tag": "markdown", "content": body}]
    if not paused:
        state = InteractionState("", "clarify", question, multi_select=True, allow_custom_input=True,
                                 options=[InteractionOption(text, str(i)) for i, text in enumerate(choices)],
                                 callback_token=key)
        form = _legacy_form(_render_multi_select_form(state))
        select = form["elements"][0]
        for option, label in zip(select["options"], choices, strict=True):
            # Keep the form values positional. Long choices stay complete above the control.
            option["text"]["content"] = label if len(label) <= 40 else label[:36] + "…"
        form["elements"][-1]["value"] = value("submit")
        elements.append(form)
    elements.append({"tag": "action", "actions": [
        {"tag": "button", "type": "default", "value": value("resume" if paused else "pause"),
         "text": {"tag": "plain_text", "content": "重新填写" if paused else "稍后填写（清空草稿）"}}]})
    card = {"config": {"update_multi": True}, "header": {"template": "blue", "title": {
        "tag": "plain_text", "content": "稍后填写 · 原时限不变" if paused else "请选择 · 可多选或补充"}},
        "elements": elements}
    serialize_card_for_delivery(card)
    return card


def project(ident, session, question):
    api = host.clarify_api()
    entry = api.get_pending(ident) if api else None
    if (not entry or not host.live_form(entry) or entry.session_key != session or entry.question != question or not entry.multi_select
            or not entry.choices or len(entry.choices) > 20
            or not all(isinstance(v, str) and v.strip() for v in entry.choices)):
        return None
    choices = tuple(entry.choices)
    if len(set(choices)) != len(choices):
        return None
    key = secrets.token_urlsafe(14)
    card = build_form(question, choices, ident, key, False)
    return card, {"hfc_entry": ref(entry), "hfc_choices": choices, "hfc_key": key,
                  "hfc_paused": False, "hfc_lock": Lock()}


def respond(adapter, event, state, value):
    try:
        return _respond(adapter, event, state, value)
    except (AttributeError, ImportError, KeyError, TypeError, IndexError, ValueError, OverflowError):
        return adapter._card_toast("无法核对当前提问，请在原会话中确认")


def _respond(adapter, event, state, value):
    from .upstream.cards import operator_refusal, validate_card_action
    from gateway.approval_actor import clarify_refusal, refusal_text
    gateway = host.clarify_api()
    if gateway is None:
        return adapter._card_toast("当前提问已失效")

    ident = value["clarify_id"]
    checked = validate_card_action(adapter, event=event, state=state, label="clarify", ident=ident)
    if not checked:
        return adapter._card_response()
    open_id, _, _, uid, union = checked
    refused, _ = operator_refusal(
        lambda actor: clarify_refusal(ident, actor, extra=adapter.config.extra),
        open_id, user_id=uid, union_id=union)
    if refused:
        return adapter._card_toast(refusal_text(refused))
    with state["hfc_lock"]:
        entry = gateway.get_pending(ident)
        choices = state["hfc_choices"]
        if (adapter._clarify_state.get(ident) is not state or not entry or state["hfc_entry"]() is not entry
                or entry.session_key != state["session_key"] or tuple(entry.choices or ()) != choices
                or not entry.multi_select or entry.question != state["question"]
                or not host.live_form(entry)):
            return adapter._card_toast("本次提问已失效")
        operation = value.get("hermes_clarify_action")
        if value.get("hfc_key") != state["hfc_key"]:
            return adapter._card_toast("请使用最新的表单")
        if operation == ("resume" if state["hfc_paused"] else "pause"):
            key = secrets.token_urlsafe(14)
            card = build_form(entry.question, choices, ident, key, not state["hfc_paused"])
            state.update(hfc_key=key, hfc_paused=not state["hfc_paused"])
            return adapter._card_response(card)
        if operation != "submit" or state["hfc_paused"]:
            return adapter._card_response()
        result = answer(choices, getattr(event.action, "form_value", None))
        if not result:
            return adapter._card_toast("请选择有效选项或填写补充内容")
        try:
            accepted = gateway.resolve_gateway_clarify(ident, result)
        except Exception:
            return adapter._card_toast("提交未确认，请检查当前提问")
        if accepted is not True:
            return adapter._card_toast("本次提问已失效或已提交")
        if adapter._clarify_state.get(ident) is state:
            del adapter._clarify_state[ident]
        return adapter._card_response(adapter._settled_clarify_card(
            state, "选择已记录", "green"))
