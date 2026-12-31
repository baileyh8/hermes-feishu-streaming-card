"""Synthetic Feishu clicks over loopback. No external listener, bot or app key."""
import asyncio
import base64
import hashlib
import json
import time
import uuid

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from lark_oapi.ws.client import Client
from lark_oapi.ws.enum import FrameType
from lark_oapi.ws.pb.pbbp2_pb2 import Frame
from websockets import connect, serve


def card_action(button, chat, operator):
    mid, value = button
    return {
        "schema": "2.0",
        "header": {"event_id": uuid.uuid4().hex, "event_type": "card.action.trigger",
                   "app_id": "lab-app", "token": "local-token", "create_time": str(int(time.time() * 1000))},
        "event": {"operator": {"open_id": operator}, "context": {"open_chat_id": chat, "open_message_id": mid},
                  "action": {"tag": "button", "value": value}},
    }


async def deliver_action(adapter, button, chat, operator, channel):
    event = card_action(button, chat, operator)
    async with asyncio.timeout(7):
        if channel == "webhook":
            return await signed_post(adapter, event)
        if channel == "websocket":
            return await socket_event(adapter, event)
        raise ValueError(channel)


async def signed_post(adapter, event):
    app = web.Application()
    app.router.add_post("/callback", adapter._handle_webhook_request)
    body = json.dumps(event).encode()
    stamp = str(int(time.time()))
    nonce = uuid.uuid4().hex
    signature = hashlib.sha256((stamp + nonce + "local-key").encode() + body).hexdigest()
    headers = {"Content-Type": "application/json", "X-Lark-Request-Timestamp": stamp,
               "X-Lark-Request-Nonce": nonce, "X-Lark-Signature": signature}
    async with TestClient(TestServer(app, host="127.0.0.1")) as client:
        # First check that a damaged request never reaches the waiting request.
        async with client.post("/callback", data=body + b" ", headers=headers) as response:
            assert response.status == 401, response.status
        async with client.post("/callback", data=body, headers=headers) as response:
            assert response.status == 200, response.status
            accepted = await response.json()
        async with client.post("/callback", data=body, headers=headers) as response:
            assert response.status == 200 and "card" not in await response.json()
        return accepted


def as_frame(event, seq=1):
    frame = Frame()
    frame.method = FrameType.DATA.value
    frame.service, frame.SeqID, frame.LogID = 1, seq, seq
    for key, val in (("type", "event"), ("message_id", event["header"]["event_id"]),
                     ("trace_id", "local"), ("sum", "1"), ("seq", "0")):
        header = frame.headers.add()
        header.key, header.value = key, val
    frame.payload = json.dumps(event).encode()
    return frame


async def socket_event(adapter, event):
    frame = as_frame(event)
    received = asyncio.get_running_loop().create_future()

    async def upstream(connection):
        try:
            await connection.send(frame.SerializeToString())
            received.set_result(await connection.recv())
        except Exception as exc:
            if not received.done():
                received.set_exception(exc)

    sdk = Client("lab-app", "local-only", event_handler=adapter._build_event_handler(), auto_reconnect=False)
    async with serve(upstream, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        async with connect(f"ws://127.0.0.1:{port}") as connection:
            sdk._conn = connection
            await sdk._handle_message(await connection.recv())
            ack = Frame()
            ack.ParseFromString(await received)
    return response_data(frame, ack)


def response_data(frame, ack):
    assert ack.SeqID == frame.SeqID and ack.LogID == frame.LogID
    envelope = json.loads(ack.payload)
    assert envelope["code"] == 200, envelope["code"]
    return json.loads(base64.b64decode(envelope["data"])) if envelope.get("data") else {}
