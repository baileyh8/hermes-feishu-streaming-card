"""Tiny Feishu IM test double, listening only on IPv4 loopback."""
import asyncio
import json
from dataclasses import dataclass
from urllib.parse import urlparse

from aiohttp import web


def buttons(node):
    """The official prompt uses actions, V5 task uses columns."""
    if isinstance(node, list):
        for value in node:
            yield from buttons(value)
    elif isinstance(node, dict):
        if node.get("tag") == "button":
            yield node
        else:
            for value in node.values():
                yield from buttons(value)


def answer_elements(card):
    return [row for row in card["body"]["elements"]
            if row.get("element_id", "").startswith("main_content")]


@dataclass
class Message:
    anchor: str
    threaded: bool
    kind: str
    content: str


class Inbox:
    def __init__(self):
        self.id_prefix = ""
        self.messages: dict[str, Message] = {}
        self.requests: list[tuple[str, str]] = []
        self.by_uuid: dict[str, tuple[str, str, str]] = {}
        self.entities = []
        self.uploads = []
        self.reject_upload = False
        self.drop_before = 0
        self.drop = 0
        self.drop_edits = 0
        self.reject_next = False
        self.uuid_conflicts = 0
        self.changed = asyncio.Event()

    async def __aenter__(self):
        from link import Link
        app = web.Application()
        self.link = Link()
        self.link.setup(app, lambda: self.domain)
        self.extra_routes(app)
        app.router.add_route("*", "/open-apis/{path:.*}", self.handle)
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        await web.TCPSite(self.runner, "127.0.0.1", 0).start()
        self.domain = f"http://127.0.0.1:{self.runner.addresses[0][1]}"
        return self

    def extra_routes(self, app):
        pass

    async def __aexit__(self, *_):
        await self.runner.cleanup()

    async def handle(self, request):
        path = urlparse(request.path).path
        if path.endswith("/bot/v3/info"):
            return web.json_response({"code": 0, "bot": {"open_id": "ou_lab_bot", "app_name": "HFC Lab"}})
        if path.endswith("/auth/v3/tenant_access_token/internal"):
            return web.json_response({"code": 0, "expire": 7200, "tenant_access_token": "lab-only"})
        if request.method == "GET" and path.startswith("/open-apis/im/v1/chats/"):
            mode = "group" if path.endswith(("/lab_group", "/oc_cron_lab")) else "p2p"
            return web.json_response({"code": 0, "data": {"chat_mode": mode, "name": "Lab"}})
        if request.method == "GET" and path.startswith("/open-apis/contact/v3/users/"):
            return web.json_response({"code": 0, "data": {"user": {"name": "Lab sender"}}})
        if path == "/open-apis/im/v1/files" and request.method == "POST":
            reader = await request.multipart()
            parts = {part.name: bytes(await part.read()) async for part in reader}
            self.uploads.append(parts["file"])
            if self.reject_upload:
                return web.json_response({"code": 230001, "msg": "file rejected in test"})
            return web.json_response({"code": 0, "data": {"file_key": "file_lab"}})
        if path.startswith("/open-apis/cardkit/v1/cards"):
            body = await request.json()
            self.entities.append((request.method, path, body))
            if request.method == "POST":
                return web.json_response({"code": 0, "data": {"card_id": "test_entity"}})
            if not path.startswith("/open-apis/cardkit/v1/cards/test_entity"):
                raise web.HTTPNotFound()
            return web.json_response({"code": 0, "data": {}})
        if not path.startswith("/open-apis/im/v1/messages"):
            raise web.HTTPNotFound()
        if request.method == "GET" and path.endswith("/om_cron_root"):
            item = {"message_id": "om_cron_root", "chat_id": "oc_cron_lab", "thread_id": "omt_cron_lab",
                    "deleted": False, "msg_type": "text", "body": {"content": '{"text":"cron topic"}'}}
            return web.json_response({"code": 0, "data": {"items": [item]}})
        if request.method == "GET" and path.endswith("/om_cron_wrong"):
            item = {"message_id": "om_cron_wrong", "chat_id": "oc_wrong", "thread_id": "omt_other",
                    "deleted": False, "msg_type": "text", "body": {"content": '{"text":"foreign"}'}}
            return web.json_response({"code": 0, "data": {"items": [item]}})
        if request.method == "GET" and path.endswith("/om_lab_root"):
            parent = {"msg_type": "text", "body": {"content": json.dumps({"text": "topic root"})},
                      "chat_id": "lab_group"}
            return web.json_response({"code": 0, "data": {"items": [parent]}})
        if request.method == "GET" and request.query.get("container_id_type") == "thread":
            return web.json_response({"code": 0, "data": {"items": [{"message_id": "om_lab_root"}]}})
        body = await request.json()
        if request.method in ("PUT", "PATCH"):
            mid = path.split("/")[-1]
            self.requests.append(("patch", mid))
            self.messages[mid].content = body["content"]
            self.changed.set()
            if self.drop_edits:
                self.drop_edits -= 1
                request.transport.close()
            return web.json_response({"code": 0, "data": {}})
        if request.method != "POST":
            raise web.HTTPMethodNotAllowed(request.method, ["PATCH", "POST"])
        anchor = path.split("/")[-2] if path.endswith("/reply") else ""
        key = body["uuid"]
        self.requests.append(("send", key))
        if self.drop_before:
            self.drop_before -= 1
            request.transport.close()
            return web.Response()
        if self.reject_next:
            self.reject_next = False
            return web.json_response({"code": 230099, "msg": "invalid card"})
        if key in self.by_uuid:
            mid, original, where = self.by_uuid[key]
            if (body["content"], anchor) != (original, where):
                self.uuid_conflicts += 1
                return web.json_response({"code": 400, "msg": "different request"})
        else:
            mid = f"om_lab_reply_{self.id_prefix}{len(self.messages) + 1}"
            self.messages[mid] = Message(anchor, body.get("reply_in_thread", False),
                                         body["msg_type"], body["content"])
            self.by_uuid[key] = (mid, body["content"], anchor)
        self.changed.set()
        if self.drop:
            self.drop -= 1
            request.transport.close()  # the write happened, but the response is lost
        return web.json_response({"code": 0, "data": {"message_id": mid}})

    async def wait_count(self, n):
        while len(self.messages) < n:
            self.changed.clear()
            await asyncio.wait_for(self.changed.wait(), timeout=4)

    def answers(self):
        rows = []
        for message in self.messages.values():
            card = json.loads(message.content)
            if message.kind == "interactive" and card.get("schema") == "2.0":
                rows.append("".join(e["content"] for e in answer_elements(card)))
        return rows

    def button(self, key, value):
        for mid, msg in self.messages.items():
            for button in buttons(json.loads(msg.content)):
                data = button.get("value", {})
                if data.get(key) == value:
                    return mid, data
        raise AssertionError("no matching button received")
