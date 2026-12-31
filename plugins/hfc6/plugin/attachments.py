"""Optional receipt counts. Hermes still selects and sends all media."""
from __future__ import annotations

from contextlib import suppress
import json
from uuid import NAMESPACE_URL, uuid5


async def observe(native, send, app, args, kwargs):
    callback = kwargs.get("record_delivery")
    if len(args) < 2 or not callable(callback):
        return await native(*args, **kwargs)
    event, bundle = args[:2]
    ok = unknown = 0

    def record(result, *extra, **flags):
        nonlocal ok, unknown
        value = callback(result, *extra, **flags)
        if getattr(result, "success", None) is True:
            ok += 1
        else:
            unknown += 1
        return value

    result = await native(*args, **dict(kwargs, record_delivery=record))
    with suppress(Exception):
        source = event.source
        failed = getattr(bundle, "staging_failed", False) is True
        if (ok or unknown or failed) and event.message_id.startswith("om_"):
            scope = [app, source.profile, source.chat_id, source.thread_id, event.message_id]
            nonce = str(uuid5(NAMESPACE_URL, "hfc/media/" + json.dumps(scope)))
            text = f"附件投递回执 · 确认 {ok} · 未确认 {unknown}"
            if failed:
                text += " · 有附件准备失败"
            await send(chat_id=source.chat_id, msg_type="text", payload=json.dumps({"text": text}),
                       reply_to=event.message_id, metadata={"thread_id": source.thread_id},
                       uuid_value=nonce)
    return result
