"""Resolve a private copy of one entry's settings. Never read a sidecar home."""
from __future__ import annotations

from copy import deepcopy
import json

from .display.config_rules import (
    READING_FIELDS, apply_chat_card_overrides, card_chat_kind, merge_card_config,
    normalize_bindings, normalize_card_config,
)
from .display.emoji_theme import normalize_emoji_theme

FOOTER = ("duration", "model", "input_tokens", "output_tokens", "context", "subscription_usage")
_ALLOWED = (set(READING_FIELDS) - {"interaction_mode"}) | {
    "layout", "approval_rule_hints", "notice_ttl", "completion_notify", "attachment_summary", "forms",
    "interaction_reminder", "_presentation_mode", "_hide_successful_tool_activity",
    # ``emoji_theme`` is documented (config_rules.DEFAULT_CONFIG, README) and already read by
    # render_options, but it was missing here, so carrying it raised "unsupported card field":
    # resolve() raised, the adapter swallowed it as {}, and every card in that profile
    # silently degraded to native text.
    "emoji_theme",
}


def validate(style):
    if type(style) is not dict or set(style) - _ALLOWED:
        raise ValueError("unsupported card field")
    notice = style.get("completion_notify", {})
    if (type(notice) is not dict or set(notice) - {"enabled", "min_duration_seconds"}
            or type(notice.get("enabled", False)) is not bool):
        raise ValueError("invalid card.completion_notify")
    normalize_card_config(style, path="card")
    if "emoji_theme" in style:
        # Cosmetic by design: an unknown theme falls back to off, it never drops the card.
        style["emoji_theme"] = normalize_emoji_theme(style["emoji_theme"])
    if style.get("layout", "task") not in ("task", "mist", "single_line"):
        raise ValueError("invalid card.layout")
    if style.get("_presentation_mode", "task") not in ("task", "classic"):
        raise ValueError("invalid reading mode")
    fields = style.get("footer_fields", list(FOOTER))
    if type(fields) is not list or any(f not in (*FOOTER, "output_rate") for f in fields):
        raise ValueError("invalid card.footer_fields")
    for name in ("max_timeline_items", "max_reasoning_chars", "max_tool_result_chars",
                 "notice_ttl", "interaction_reminder"):
        if name in style and (type(style[name]) is not int or not 0 <= style[name] <= 86400):
            raise ValueError("invalid card." + name)
    for key in ("timeline_expanded", "hide_completed_tool_activity", "stream_thinking_to_body",
                "show_reasoning", "forms", "attachment_summary", "_hide_successful_tool_activity"):
        if key in style and type(style[key]) is not bool:
            raise ValueError("invalid card." + key)
    if len(json.dumps(style)) > 4096:
        raise ValueError("oversized display settings")
    return style


def resolve(source, profile, app, chat, kind):
    profile_settings = source.get("profiles", {}).get(profile or "default", {})
    style, bindings = {}, {}
    for layer in (source, profile_settings, source.get("bots", {}).get(app, {}),
                  profile_settings.get("bots", {}).get(app, {})):
        raw = deepcopy(layer.get("card", {}))
        if not isinstance(raw, dict):
            raise ValueError("invalid card settings")
        normalize_card_config(raw, path="card")
        style = merge_card_config(style, raw)
        bindings.update(deepcopy(layer.get("bindings", {})))
    normalize_bindings(bindings)
    mode = bindings["default_delivery"]
    if isinstance(mode, dict):
        mode = mode.get(card_chat_kind(kind), "card")
    enabled = chat in bindings["card_chats"] or (chat not in bindings["native_chats"] and mode == "card")
    return validate(apply_chat_card_overrides(style, chat_type=kind, chat_id=chat)), enabled


def preview(source, profile="", app="", chat="", kind=""):
    """Read-only preview for both a V5 mapping and the native settings tree."""
    style, enabled = resolve(source, profile, app, chat, kind)
    return {"delivery": "card" if enabled else "native", "card": style}


def preview_v5(source, profile="", app="", chat="", kind=""):
    """Map supported V5 display fields only. Never output bot credentials."""
    def display(layer):
        raw = layer.get("card", {})
        fields = {key: deepcopy(value) for key, value in raw.items()
                  if key in _ALLOWED or key == "chat_overrides"}
        if "completion_notify" in fields and isinstance(fields["completion_notify"], dict):
            fields["completion_notify"] = {k: v for k, v in fields["completion_notify"].items()
                                           if k in ("enabled", "min_duration_seconds")}
        return {"card": fields, "bindings": {k: v for k, v in layer.get("bindings", {}).items()
                if k in ("default_delivery", "native_chats", "card_chats")}}

    def project(scope):
        result = display(scope)
        bots = scope.get("bots", {}).get("items", {})
        matches = [item for item in bots.values() if app and item.get("app_id") == app]
        if len(matches) > 1:
            raise ValueError("ambiguous V5 bot")
        if matches:
            result["bots"] = {app: display(matches[0])}
        return result

    tree = project(source)
    key = profile or "default"
    tree["profiles"] = {key: project(source.get("profiles", {}).get(key, {}))}
    return preview(tree, key, app, chat, kind)
