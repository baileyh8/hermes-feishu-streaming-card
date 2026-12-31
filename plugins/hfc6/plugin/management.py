"""Read-only diagnostics and opt-in lifecycle of explicitly classified notices."""
from __future__ import annotations

import asyncio
from contextlib import suppress

from .capabilities import accepts
from .display.config_rules import SUPPRESSIBLE_NOTICE_KINDS
from .settings import preview


def register(ctx, registry, factory, settings):
    register_command = getattr(ctx, "register_command", None)

    def command(raw_args="", **kwargs):
        name = raw_args.strip().lower() or "help"
        if name not in ("status", "doctor", "monitor"):
            return "/hfc status 查看提供方与默认布局\n/hfc doctor 检查接口与配置\n/hfc monitor 查看通知策略"
        provider = registry.get("feishu")
        if not provider or provider.adapter_factory is not factory:
            return "HFC · 当前飞书提供方已变更或未注册，请检查插件冲突。"
        try:
            policy = preview(settings)
        except (ValueError, TypeError, AttributeError):
            return "HFC · 配置无效，受影响会话使用原生消息。"
        style = policy["card"]
        if name == "doctor":
            missing = [key for key in ("register_platform", "register_hook", "register_command")
                       if not callable(getattr(ctx, key, None))]
            return ("HFC · hfc-feishu 已注册，默认配置有效。"
                    + ("缺少接口 " + ", ".join(missing) if missing else "平台、观察和命令接口可用。"))
        if name == "monitor":
            return (f"HFC · 默认静默 {len(style.get('suppressed_notice_kinds', []))} 类结构化通知"
                    f" · 撤回 {style.get('notice_ttl', 0)} 秒 · 未分类消息照常投递")
        return f"HFC · hfc-feishu · 默认 {policy['delivery']} · {style.get('layout', 'task')}"

    if accepts(register_command, "hfc", command, description="HFC", args_hint="command"):
        register_command("hfc", command, description="HFC 飞书卡片诊断", args_hint="help|status|doctor|monitor")


def notice_kind(metadata):
    if (not isinstance(metadata, dict) or metadata.get("system_notice") is not True
            or metadata.get("expect_edits") or metadata.get("notify")):
        return None
    kind = metadata.get("notice_kind")
    return kind if isinstance(kind, str) and kind in SUPPRESSIBLE_NOTICE_KINDS else None


class Timers:
    def __init__(self):
        self.pending = set()

    def later(self, delay, call, *args):
        if not delay or len(self.pending) >= 128:
            return

        async def scheduled():
            await asyncio.sleep(delay)
            with suppress(Exception):
                await call(*args)
        task = asyncio.create_task(scheduled())
        self.pending.add(task)
        task.add_done_callback(self.pending.discard)

    async def stop(self):
        tasks = tuple(self.pending)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def notify_completion(adapter, slot, outcome):
    """Notify only after Hermes confirms this turn and Feishu confirms its card."""
    import json
    from uuid import UUID, uuid5

    settings = (slot.style or {}).get("completion_notify", {})
    if (settings.get("enabled") is not True or outcome != "success"
            or slot.owner.app != adapter._app_id or slot.notified or not slot.closed
            or not slot.message_id.startswith("om_") or slot.pending or slot.preface
            or slot.handed_off or slot.boundary or slot.native or slot.sealed_seconds is None
            or slot.sealed_seconds < settings.get("min_duration_seconds", 0)):
        return
    slot.notified = True
    # Only a reminder. An uncertain result never reopens the answer obligation.
    with suppress(Exception):
        await adapter._send_raw_message(
            chat_id=slot.owner.chat, msg_type="text", payload=json.dumps({"text": "回复已完成，请查看上方卡片。"}),
            reply_to=slot.message_id, metadata={"thread_id": slot.owner.thread},
            uuid_value=str(uuid5(UUID(slot.nonce), "completion")),
        )
