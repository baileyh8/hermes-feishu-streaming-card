"""Loopback-only endpoint negotiation, WS connection, input and close handshake."""
import asyncio
from contextlib import asynccontextmanager
import importlib
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch
import uuid

from aiohttp import web
from lark_oapi.ws.enum import FrameType
from lark_oapi.ws.pb.pbbp2_pb2 import Frame
from transports import as_frame, response_data


class Link:
    def __init__(self):
        self.open = asyncio.Event()
        self.closed = asyncio.Event()
        self.links = 0
        self.stock_retry = False
        self.grants = 0
        self.inbound = asyncio.Queue()
        self.sequence = 0

    def setup(self, app, domain):
        self.domain = domain
        app.router.add_post("/callback/ws/endpoint", self.grant)
        app.router.add_get("/lab/connection", self.accept)

    async def grant(self, request):
        assert await request.json() == {"AppID": "lab-app", "AppSecret": "local-only"}
        self.grants += 1
        base = self.domain().replace("http://", "ws://")
        return web.json_response({"code": 0, "data": {
            "URL": base + "/lab/connection?device_id=fixture&service_id=1"}})

    async def accept(self, request):
        assert request.query.get("device_id") == "fixture"
        sock = web.WebSocketResponse()
        await sock.prepare(request)
        self.sock = sock
        self.links += 1
        self.open.set()
        try:
            async for message in sock:
                if message.type == web.WSMsgType.BINARY:
                    frame = Frame()
                    frame.ParseFromString(message.data)
                    if frame.method == FrameType.DATA.value:
                        await self.inbound.put(frame)
        finally:
            self.closed.set()
        return sock

    async def send(self, event):
        self.sequence += 1
        sent = as_frame(event, self.sequence)
        await self.sock.send_bytes(sent.SerializeToString())
        ack = await asyncio.wait_for(self.inbound.get(), timeout=5)
        return response_data(sent, ack)

    async def message(self, user, suffix, *, text=None):
        return await self.send({
            "schema": "2.0",
            "header": {"event_id": uuid.uuid4().hex, "event_type": "im.message.receive_v1",
                       "token": "local-token", "app_id": "lab-app", "create_time": str(int(time.time()*1000))},
            "event": {"sender": {"sender_type": "user", "sender_id": {"open_id": user}},
                      "message": {"chat_id": "lab_group", "chat_type": "group", "message_type": "text",
                                  "message_id": "om_ws_" + suffix, "thread_id": "lab_topic",
                                  "root_id": "om_lab_root", "parent_id": "om_lab_root",
                                  "content": json.dumps({"text": text or suffix}), "mentions": []}}})


@asynccontextmanager
async def connected(adapter, inbox):
    # Only the service host changes, not connect(), the lock, SDK or dispatcher.
    mod = importlib.import_module(adapter._prepare_client.__module__)
    with patch.object(mod, "FEISHU_DOMAIN", inbox.domain):
        assert await adapter.connect(), adapter.fatal_error_code
        try:
            await asyncio.wait_for(inbox.link.open.wait(), 8)
            assert adapter._bot_open_id == "ou_lab_bot"
            yield inbox.link
        finally:
            loop = adapter._ws_thread_loop
            try:
                await adapter.disconnect()
            except RuntimeError as exc:
                # Stock 2.1.5 can race its own SDK CLOSE. Report it explicitly.
                # HFC must complete on the first call.
                if (hasattr(adapter, "book") or str(exc) != "Event loop is closed"
                        or not loop or not loop.is_closed()):
                    raise
                inbox.link.stock_retry = True
                await adapter.disconnect()
        await asyncio.wait_for(inbox.link.closed.wait(), 5)
        assert inbox.link.sock.close_code == 1000, inbox.link.sock.close_code
        assert inbox.link.links == inbox.link.grants == 1


async def competitor(domain):
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-BIS", sys.argv[0], sys.argv[1], sys.argv[2], "competitor", domain,
        env={**os.environ, "HERMES_GATEWAY_LOCK_DIR": str(Path.cwd() / "locks")}, cwd=Path.cwd(), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    try:
        out, err = await asyncio.wait_for(proc.communicate(), 30)
        assert proc.returncode == 0 and out.splitlines()[-1] == b"refused", (out+err)[-1000:]
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
