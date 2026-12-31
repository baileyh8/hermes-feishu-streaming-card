"""Read-only Hermes plugin callbacks scoped to the adapter's borrowed inbound event."""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from threading import Lock
import time
from weakref import ref

from .capabilities import accepts
from .delivery import Owner
from .display.display_redaction import redact_diagnostic_text
from .display.render import mask_approval_scope
from .display.turn_metrics import TurnMetrics, metric_count
from .facts import MAX_STEPS, Facts, Step, label

HOOKS = ("pre_llm_call", "post_api_request", "on_tool_start", "post_tool_call", "on_stream_delta")
_MAX_THINKING = 4096
_TERMINAL = {"ok": "success", "error": "failed", "denied": "cancelled", "blocked": "cancelled",
             "cancelled": "cancelled", "canceled": "cancelled"}


@dataclass(frozen=True)
class Options:
    tools: str = "hidden"
    live_tools: bool = False
    reasoning: bool = False

    @classmethod
    def read(cls, config, card, resolve):
        # Hermes can already overlay tool lines in native frames. Never parse
        # user text to strip them. Only add live tool rows when that rail is off.
        native = resolve(config, "feishu", "tool_progress")
        disabled = native in ("off", "log")
        card = card if isinstance(card, dict) else {}
        tools = card.get("tool_activity", "hidden" if disabled else "full")
        if tools not in ("full", "summary", "hidden"):
            tools = "hidden"
        reasoning = (config["plugins"].get("stream_reasoning_deltas") is True
                     and card.get("show_reasoning") is True
                     and not resolve(config, "feishu", "show_reasoning"))
        return cls(tools, native == "off" and tools != "hidden", reasoning)


def _id(value):
    return value if type(value) is str and 0 < len(value) <= 256 and value.strip() else ""


def _safe_detail(values, prior=""):
    # Never render command/path values, strings from args or raw errors.
    args = values.get("args")
    parts = []
    if isinstance(args, dict):
        if args.get("background") is True:
            parts.append("后台")
        limit = args.get("limit")
        if type(limit) is int and 0 < limit < 10_000_000:
            parts.append(f"上限 {limit}")
    if prior:
        if "后台" in prior and "后台" not in parts:
            parts.insert(0, "后台")
        if "上限 " in prior and not any(p.startswith("上限 ") for p in parts):
            parts.append(prior.split(" · ")[-1])
    if values.get("status") in ("error", "blocked", "denied"):
        reason = {"TimeoutError": "超时", "PermissionError": "权限不足",
                  "FileNotFoundError": "文件不存在", "ConnectionError": "连接失败"}.get(
                      values.get("error_type"))
        if reason or values.get("status") in ("blocked", "denied"):
            parts.append(reason or "已拒绝")
    return " · ".join(parts)


class Turn:
    """No model, callbacks, prompts, tool payloads or executor handles retained."""

    def __init__(self, options: Options):
        self.options = options
        self.lock = Lock()
        self.owner = None
        self.session = self.turn = self.task = ""
        self.metrics = TurnMetrics(time.time())
        self.calls: dict[tuple[str, str], Step] = {}
        self.overflow = False
        self.thinking = self.quota = ""
        self.iteration = self.completed = 0
        self.only_tools = True
        self.sealed: Facts | None = None

    def observe(self, owner: Owner, session: str, kind: str, values: dict) -> bool:
        """True asks for an eventual refresh. Nothing returned to Hermes."""
        turn = _id(values.get("turn_id"))
        if not turn or not session or values.get("session_id") != session:
            return False
        with self.lock:
            if self.sealed is not None:
                return False
            if kind == "pre_llm_call":
                task = _id(values.get("task_id"))
                if (self.owner is None and task and values.get("platform") == "feishu"
                        and not values.get("parent_session_id")
                        and values.get("sender_id") in (None, "", owner.actor)):
                    self.owner, self.session, self.turn, self.task = owner, session, turn, task
                return False
            if (owner, session, turn) != (self.owner, self.session, self.turn):
                return False
            if kind == "on_stream_delta":
                return self._reasoning(values)
            if values.get("task_id") != self.task:
                return False
            if kind == "post_api_request" and values.get("platform") == "feishu":
                self._api(values)
            if kind in ("on_tool_start", "post_tool_call") and self.options.tools != "hidden":
                return self._tool(kind, values) and self.options.live_tools
        return False

    def _reasoning(self, values):
        text = values.get("delta")
        seq = metric_count(values.get("iteration"))
        if (not self.options.reasoning or values.get("kind") != "reasoning"
                or values.get("surface") != "feishu" or not seq or seq < self.iteration
                or seq <= self.completed or type(text) is not str or not text):
            return False
        if seq != self.iteration:
            self.thinking, self.iteration = "", seq
        room = _MAX_THINKING - len(self.thinking)
        if room <= 0:
            return False
        self.thinking += text[:room]
        return True

    def _api(self, values):
        rid = _id(values.get("api_request_id"))
        metrics = self.metrics
        if rid in metrics.request_ids:
            return
        # Only counters and V5 metrics are consumed. Never inspect assistant_message,
        # response, headers, API base or the conversation history.
        metrics.observe_api(values)
        self.quota = ""
        # Only a snapshot on this exact API event with matching account and route.
        usage = values.get("subscription_usage")
        if (isinstance(usage, dict) and _id(values.get("account_id"))
                and values["account_id"] == usage.get("account_id")
                and usage.get("provider") == values.get("provider")
                and usage.get("model") == values.get("model")
                and isinstance(usage.get("windows"), list) and len(usage["windows"]) <= 2):
            from .display.subscription_usage import uses_codex_subscription, format_subscription_usage
            if uses_codex_subscription(values.get("model"), values.get("provider")):
                self.quota = format_subscription_usage(usage)
        count = metric_count(values.get("api_call_count"))
        # A missing event, a gap, or even one character of model text makes
        # the native placeholder indistinguishable from a literal preamble.
        self.only_tools = (self.only_tools and rid in metrics.request_ids
                           and count == len(metrics.request_ids) == self.completed + 1
                           and metric_count(values.get("assistant_content_chars")) == 0
                           and bool(metric_count(values.get("assistant_tool_call_count"))))
        seq = count or len(metrics.request_ids)
        if seq >= self.completed:
            self.completed = seq
            metrics.context_limit = metric_count(values.get("context_length")) or None
        else:
            # An out-of-order notification cannot establish current occupancy.
            metrics.context_used = metrics.context_limit = None
        if rid not in metrics.request_ids:
            metrics.context_limit = None

    def tool_only_before_prompt(self, owner: Owner) -> bool:
        with self.lock:
            return (self.sealed is None and self.only_tools and self.completed > 0
                    and self.owner is not None and replace(owner, anchor=self.owner.anchor) == self.owner)

    def pending_tool(self):
        with self.lock:
            pending = [k for k, step in self.calls.items() if step.status == "running"]
            return pending[0] if len(pending) == 1 else None

    def deny_click(self, key):
        # Record only the button that the official adapter accepted. Hermes
        # still establishes the outcome; no new resolution path lives here.
        with self.lock:
            step = self.calls.get(key)
            if step and step.status == "running" and self.sealed is None:
                self.calls[key] = replace(step, detail="已选拒绝")

    def _tool(self, kind, values):
        rid, call = _id(values.get("api_request_id")), _id(values.get("tool_call_id"))
        name = label(values.get("tool_name"), tool=True)
        if not name or not call or rid not in self.metrics.request_ids:
            return False
        key = (rid, call)
        previous = self.calls.get(key)
        if previous and (previous.status != "running" or previous.name != name or kind == "on_tool_start"):
            return False
        if previous is None and len(self.calls) >= MAX_STEPS:
            # Never present the first N calls as a complete history.
            self.overflow = True
            return False
        if kind == "on_tool_start":
            self.calls[key] = Step(name, "running", started=time.time(), detail=_safe_detail(values))
        else:
            status = _TERMINAL.get(values.get("status"))
            if not status:
                return False
            duration = metric_count(values.get("duration_ms"))
            detail = _safe_detail(values, previous.detail if previous else "")
            if previous and previous.detail == "已选拒绝" and status in ("failed", "cancelled"):
                detail = "已选拒绝"
            self.calls[key] = Step(name, status, duration, detail=detail)
        return True

    def snapshot(self, owner: Owner, *, final: bool = False) -> Facts | None:
        with self.lock:
            if self.owner is None or replace(owner, anchor=self.owner.anchor) != self.owner:
                return None
            if self.sealed is not None:
                return self.sealed if final else None
            tools = tuple(self.calls.values())
            if not final:
                # Redact the assembled window, never each fragment separately.
                # The adapter also applies Hermes' own chat-egress policy.
                thinking = mask_approval_scope(redact_diagnostic_text(self.thinking)).strip()
                return Facts(tools if self.options.live_tools else (), thinking=thinking,
                             live_summary=self.options.tools == "summary", overflow=self.overflow and self.options.live_tools)
            self.thinking = ""
            metrics = self.metrics
            if self.completed > len(metrics.request_ids):
                metrics.usage_complete = False
            payload = metrics.payload(time.time())
            tokens = payload.get("tokens", {})
            known = not metrics.route_mixed
            context = payload.get("context", {}) if known else {}
            model = label(payload.get("model")) if known else ""
            rate = payload.get("rate", {}) if known else {}
            self.sealed = Facts(
                tuple(replace(t, started=None) for t in tools), model,
                label(payload.get("provider")) if model else "",
                tokens.get("input_tokens"), tokens.get("output_tokens"),
                context.get("used_tokens"), context.get("max_tokens") if "used_tokens" in context else None,
                overflow=self.overflow, rate=rate.get("output_tps"), basis=rate.get("basis", ""),
                quota=self.quota if known and model and self.completed == len(metrics.request_ids) else "",
            )
            return self.sealed


class Scope:
    """ContextVars follow Hermes' worker threads. There is no 'last active chat' index."""

    def __init__(self, adapter, event):
        self.adapter, self.event = ref(adapter), ref(event)
        self.loop = asyncio.get_running_loop()
        self.turn: Turn | None = None
        self.slot = None
        self.pending = False
        self.lock = Lock()

    def feed(self, kind, values, options):
        adapter, event = self.adapter(), self.event()
        if not adapter or not event:
            return
        route = adapter._observation_route(event)
        if not route:
            return
        with self.lock:
            if self.turn is None:
                if kind != "pre_llm_call":
                    return
                if callable(options):
                    options = options(adapter, event)
                self.turn = Turn(options)
            if self.turn.observe(*route, kind, values) and not self.pending:
                self.pending = True
                self.loop.call_soon_threadsafe(self._schedule)

    def _schedule(self):
        self.loop.call_later(0.12, self._refresh)

    def _refresh(self):
        with self.lock:
            self.pending = False
        adapter = self.adapter()
        if adapter is not None and self.slot is not None:
            adapter._refresh_observations(self, self.slot())


CURRENT: ContextVar[Scope | None] = ContextVar("hfc6_display_scope", default=None)


@contextmanager
def borrow(adapter, event):
    token = CURRENT.set(Scope(adapter, event))
    try:
        yield
    finally:
        CURRENT.reset(token)


def available_hooks(advertised, reasoning):
    # Binding a turn comes first. Tool rows need both lifecycle events.
    # Reasoning needs request completion to discard the previous iteration.
    if advertised is not None and not isinstance(advertised, (dict, set, frozenset, list, tuple)):
        return ()
    names = {kind for kind in HOOKS if advertised is None or kind in advertised}
    if "pre_llm_call" not in names:
        return ()
    if not {"on_tool_start", "post_tool_call"} <= names:
        names.difference_update(("on_tool_start", "post_tool_call"))
    if not reasoning or "post_api_request" not in names:
        names.discard("on_stream_delta")
    return tuple(kind for kind in HOOKS if kind in names)


def register(ctx, config):
    if not accepts(getattr(ctx, "register_hook", None), "pre_llm_call", None):
        return
    try:
        from gateway.display_config import resolve_display_setting
        from hermes_cli import plugins
    except ImportError:
        return
    if not accepts(resolve_display_setting, config, "feishu", "tool_progress"):
        return

    def scoped_options(adapter, event):
        style, enabled = adapter._policy(event)
        if not enabled:
            return Options()
        # A reading preset alone must never opt into reasoning.
        raw = adapter._settings
        allowed = [raw, raw.get("profiles", {}).get(event.source.profile or "default", {})]
        allowed += [scope.get("bots", {}).get(adapter._app_id, {}) for scope in allowed]
        if not any(layer.get("card", {}).get("show_reasoning") is True for layer in allowed):
            style["show_reasoning"] = False
        return Options.read(config, style, resolve_display_setting)

    enabled = set()

    def observer(kind):
        def receive(**values):
            if kind not in enabled:
                return
            if kind == "on_stream_delta" and values.get("kind") != "reasoning":
                return
            scope = CURRENT.get()
            if scope is not None:
                try:
                    scope.feed(kind, values, scoped_options)
                except Exception:
                    # Display failure cannot block inference, mutate a tool result
                    # or leak a payload into diagnostics.
                    return
        return receive

    reasoning = config["plugins"].get("stream_reasoning_deltas") is True
    for kind in available_hooks(getattr(plugins, "VALID_HOOKS", None), reasoning):
        try:
            if ctx.register_hook(kind, observer(kind)) is not False:
                enabled.add(kind)
        except (ValueError, TypeError, KeyError, AttributeError, NotImplementedError):
            continue
    # An incomplete pair is not a timeline. Inert callbacks also cover hosts
    # which register a callback before reporting a failure.
    enabled.intersection_update(available_hooks(enabled, reasoning))
    return frozenset(enabled)
