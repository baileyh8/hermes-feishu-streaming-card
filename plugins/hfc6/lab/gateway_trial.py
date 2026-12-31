"""Isolated unmodified gateway.run under the lab protocol peer, using dummy credentials."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import html
import json
import os
from pathlib import Path
import re
import shutil
import signal
import sqlite3
import sys
import sysconfig
import time
from tempfile import TemporaryDirectory

from aiohttp import web
from link import competitor
from loopback import Inbox, answer_elements, buttons as card_buttons
from transports import card_action


class Peer(Inbox):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.choice = ""
        self.asked = set()
        self.docs = []
        self.accepted = asyncio.Event()
        self.release = asyncio.Event()
        self.hold = False
        self.injected = set()
        self.attempts = []
        self.id_prefix = sys.argv[2] + "_"

    def prepare_restart(self):
        assert self.link.closed.is_set() and self.link.inbound.empty()
        self.link.open.clear()
        self.link.closed.clear()
        self.link.grants = self.link.links = 0

    def extra_routes(self, app):
        app.router.add_get("/open-apis/docx/v1/documents/{key}/raw_content", self.document)
        app.router.add_post("/v1/chat/completions", self.complete)
        app.router.add_get("/v1/models", self.models)

    async def handle(self, request):
        barrier = False
        if "/messages" in request.path and request.method in ("POST", "PATCH", "PUT"):
            raw = await request.json()
            if "answer-lab-" in raw.get("content", ""):
                self.attempts.append((request.method, request.path, raw))
                barrier = self.hold
                if raw.get("msg_type") == "interactive":
                    for change in ("reject", "timeout"):
                        if "answer-lab-" + change in raw["content"] and change not in self.injected:
                            if change == "reject":
                                self.reject_next = True
                            else:
                                self.drop = 1
                            self.injected.add(change)
        if barrier and sys.argv[3] == "stream-before":
            self.accepted.set()
            await self.release.wait()
            return web.Response(status=503)
        response = await super().handle(request)
        if barrier:
            self.accepted.set()
            await self.release.wait()
        return response

    async def wait_for_text(self, text, *, exact=False):
        async with asyncio.timeout(25):
            while not (text in self.answers() if exact else any(text in m.content for m in self.messages.values())):
                self.changed.clear()
                await self.changed.wait()

    async def document(self, request):
        key = request.match_info["key"]
        self.docs.append(key)
        if sys.argv[3] == "activity-test":
            await self.wait_for_text("feishu_doc_read")
            assert len(self.messages) == 1
            assert "执行中" in next(iter(self.messages.values())).content
        if key == "lab-visible":
            return web.json_response({"code": 0, "data": {"content": "mock-document-ok"}})
        return web.json_response({"code": 1770032, "msg": "lab access denied"})

    async def models(self, request):
        return web.json_response({"object": "list", "data": [{"id": name, "object": "model"} for name in ("hfc-lab", "hfc-lab-alt")]})

    async def complete(self, request):
        data = await request.json()
        main = bool(data.get("tools"))
        if main:
            self.calls.append(data)
        base = {"id": "chatcmpl-lab", "created": int(time.time()), "model": "hfc-lab"}
        text = "answer-lab-" + (self.choice or sys.argv[2]) if main else "lab-title"
        if main and self.choice == "emoji":
            text = "✅"
        if main and self.choice == "long":
            text += " " + ("完整保留" * 900) + " lab-end"
        tool = None
        if main and self.choice.startswith("lab-") and self.choice not in self.asked:
            names = [t["function"]["name"] for t in data["tools"]]
            assert "feishu_doc_read" in names, names
            self.asked.add(self.choice)
            text = ""
            tool = {"type": "function", "id": "call_doc_" + self.choice,
                    "function": {"name": "feishu_doc_read",
                                 "arguments": json.dumps({"doc_token": self.choice})}}
        elif main and self.choice and self.choice not in self.asked:
            assert "write_file" in [x["function"]["name"] for x in data["tools"]]
            self.asked.add(self.choice)
            text = "before-" + self.choice
            if sys.argv[3] == "approval-activity":
                # Same bytes at the stream boundary, different origins. The
                # second preamble is literal assistant content and must survive.
                text = "" if self.choice == "approve_once" else "⏸ 等待审批中..."
            tool = {"type": "function", "id": "call_" + self.choice,
                    "function": {"name": "write_file", "arguments": json.dumps({
                        "path": str(Path.cwd() / (self.choice + ".hfc6")), "content": "test-" + self.choice})}}
        if data.get("stream"):
            rows = []
            deltas = [({"role": "assistant", "content": text[:5]}, None), ({"content": text[5:]}, None)]
            preview = main and (sys.argv[3] == "activity-test" or
                                (sys.argv[3] == "approval-activity" and tool is not None))
            if preview:
                deltas.insert(0, ({"role": "assistant", "reasoning_content":
                                    "核对测试清单 api_key=only-a-synthetic-secret" if tool else "归纳测试结果"}, None))
            if tool:
                deltas.append(({"tool_calls": [dict(tool, index=0)]}, None))
            deltas.append(({}, "tool_calls" if tool else "stop"))
            for delta, reason in deltas:
                row = dict(base, object="chat.completion.chunk",
                           choices=[{"index": 0, "delta": delta, "finish_reason": reason}])
                if main and reason:
                    prompt, output = (210, 12) if len(self.calls) == 1 else (320, 24)
                    row["usage"] = {"prompt_tokens": prompt, "completion_tokens": output,
                                    "total_tokens": prompt + output}
                rows.append("data: " + json.dumps(row) + "\n\n")
            if preview:
                stream = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
                await stream.prepare(request)
                await stream.write(rows.pop(0).encode())
                marker = "核对测试清单" if tool else "归纳测试结果"
                await self.wait_for_text(marker)
                [live] = [m.content for m in self.messages.values() if marker in m.content]
                if sys.argv[3] == "activity-test":
                    assert len(self.messages) == 1
                assert "实时思考" in live and "only-a-synthetic-secret" not in live
                if not tool:
                    assert "feishu_doc_read" in live and "✓" in live
                await stream.write(("".join(rows) + "data: [DONE]\n\n").encode())
                await stream.write_eof()
                return stream
            if main and sys.argv[3] == "stream-patch":
                stream = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
                await stream.prepare(request)
                await stream.write(rows.pop(0).encode())
                await self.wait_for_text(text[:5], exact=True)
                await stream.write(("".join(rows) + "data: [DONE]\n\n").encode())
                await stream.write_eof()
                return stream
            return web.Response(text="".join(rows) + "data: [DONE]\n\n", content_type="text/event-stream")
        if tool:
            return web.json_response(dict(base, object="chat.completion",
                choices=[{"index": 0, "message": {"role": "assistant", "content": "", "tool_calls": [tool]},
                          "finish_reason": "tool_calls"}]))
        return web.json_response(dict(base, object="chat.completion",
                                      choices=[{"index": 0, "message": {"role": "assistant", "content": text},
                                                "finish_reason": "stop"}]))


@asynccontextmanager
async def gateway(peer, runtime, *, crash=False):
    root = Path.cwd()
    assert (root / ".lab").exists()
    state = root / "state"
    guard = root / "guard"
    guard.mkdir(exist_ok=True)
    shutil.copyfile(Path(__file__).with_name("gateway_guard.py"), guard / "sitecustomize.py")
    settings = state / "config.yaml"
    cfg = settings.read_text()
    # No home channel or admin setup prompts in the single-reply scenario.
    # Both test members are ordinary group users.
    role = "group_allow_admin_from: [lab-admin]" if sys.argv[3] == "activity-test" else ""
    settings.write_text(cfg + f"""
auth:
  adopt_external_logins: false
model:
  default: hfc-lab
  provider: custom
  api_mode: chat_completions
  base_url: {peer.domain}/v1
  api_key: local-only
  context_length: 128000
auxiliary:
  title_generation:
    enabled: false
tools:
  tool_search:
    enabled: "off"
platform_toolsets:
  feishu: {"[file, feishu_doc]" if sys.argv[3] in ("control-test", "nostream-test", "activity-test") else "[file]"}
platforms:
  feishu:
    enabled: true
    extra:
      require_mention: false
      {role}
      group_rules:
        lab_group:
          require_mention: false
          allowlist: [member-a, member-b]
streaming:
  enabled: {"false" if sys.argv[3] == "nostream-test" else "true"}
  cursor: ""
  edit_interval: 0.01
  buffer_threshold: 1
approvals:
  approvers: []
security:
  protected_instruction_extra_patterns: ["*.hfc6"]
terminal:
  cwd: "{root}"
""")
    env = {**os.environ, "XDG_RUNTIME_DIR": runtime, "PYTHONPATH": os.pathsep.join((str(guard), sys.argv[1], sysconfig.get_path("purelib"))),
           "HERMES_GATEWAY_LOCK_DIR": str(root / "locks"), "HFC_LAB_DOMAIN": peer.domain,
           "FEISHU_APP_ID": "lab-app", "FEISHU_APP_SECRET": "local-only",
           "FEISHU_VERIFICATION_TOKEN": "local-token", "FEISHU_ALLOWED_USERS": "member-a,member-b",
           "FEISHU_REQUIRE_MENTION": "false", "FEISHU_CONNECTION_MODE": "websocket",
           "OPENAI_API_KEY": "local-only", "OPENAI_BASE_URL": peer.domain + "/v1",
           "HERMES_NO_UPDATE_CHECK": "1"}
    capture = os.environ.get("HFC_LAB_V5") == "1" and sys.argv[3] == "gateway-test"
    if capture:
        (root / "registration.json").unlink(missing_ok=True)
        env["HFC_LAB_CAPTURE_PLUGINS"] = "1"
    log = root / ("gateway-" + sys.argv[2] + ".log")
    with log.open("wb") as f:
        proc = await asyncio.create_subprocess_exec(sys._base_executable, "-B", "-s", "-P", "-m", "gateway.run",
                                                    cwd=root, env=env, stdout=f, stderr=f)
    try:
        async with asyncio.timeout(45):
            while not peer.link.open.is_set():
                if proc.returncode is not None:
                    raise RuntimeError("gateway exited before connection")
                try:
                    await asyncio.wait_for(peer.link.open.wait(), .2)
                except TimeoutError:
                    pass
        assert int((root / "guard-ready").read_text()) == proc.pid
        yield proc
    finally:
        if proc.returncode is None:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), 25)
            except TimeoutError:
                proc.kill()
                await proc.wait()
                raise
        settings.write_text(cfg)
    await asyncio.wait_for(peer.link.closed.wait(), 5)
    assert peer.link.grants == peer.link.links == 1
    assert peer.link.sock.close_code == (1006 if crash else 1000), peer.link.sock.close_code
    if capture:
        actual = json.loads((root / "registration.json").read_text())
        assert actual.pop("pid") == proc.pid
        upgraded = sys.argv[2] == "enhanced"
        assert actual == {
            "provider": "hfc-feishu" if upgraded else "feishu", "hooks": 4 if upgraded else 0, "tools": 5,
            "v5_hooks": 0 if upgraded else 12, "v5_version": os.environ["HFC_LAB_COMPAT_VERSION"],
            "v5_source": "entrypoint", "v5_loaded": not upgraded,
            "enabled": ["hfc-feishu"] if upgraded else ["feishu", "hermes-feishu-card"]
        }, actual
        peer.registration = actual


async def run():
    with TemporaryDirectory(prefix="hfc6-gw.", dir="/tmp") as runtime:
        if sys.argv[3] in ("control-test", "nostream-test"):
            await controls(runtime)
        elif sys.argv[3] in ("stream-crash", "stream-before", "stream-patch"):
            await stream_crash(runtime)
        elif sys.argv[3] == "wire-test":
            await wire_cases(runtime)
        elif sys.argv[3] == "activity-test":
            await activity(runtime)
        else:
            await exercise(runtime)


async def reply(peer, text):
    await peer.wait_for_text(text)
    async with asyncio.timeout(8):
        while not sql("SELECT 1 FROM session_admissions WHERE status='terminal' "
                      "AND outcome='completed' ORDER BY seq DESC LIMIT 1") or sql(
                "SELECT 1 FROM session_admissions WHERE status NOT IN ('terminal','unknown')"):
            await asyncio.sleep(0.05)
    assert sum(text in m.content for m in peer.messages.values()) == 1
    return next(m for m in peer.messages.values() if text in m.content)


async def permission(peer, choice):
    peer.choice = choice
    previous = set(peer.messages)
    path = Path(choice + ".hfc6")
    assert not path.exists()
    await peer.link.message("member-a", "try-" + choice)
    async with asyncio.timeout(16):
        while True:
            buttons = [(mid, btn["value"]) for mid, m in peer.messages.items() if mid not in previous
                       for btn in card_buttons(json.loads(m.content))
                       if "hermes_action" in btn.get("value", {})]
            if buttons:
                break
            peer.changed.clear()
            await peer.changed.wait()
    assert {v["hermes_action"] for _, v in buttons} == {"approve_once", "deny"}
    assert len({mid for mid, _ in buttons}) == 1
    valid = next(b for b in buttons if b[1]["hermes_action"] == choice)
    other = next(b for b in buttons if b != valid)
    prompt = json.loads(peer.messages[valid[0]].content)
    assert prompt["header"]["title"]["content"] == "Hermes Agent · 等待审批"
    # The host can supply a guarded write preview instead of the older target label.
    # Require the exact visible target, data and audience when that API is present.
    from gateway import approval_actor
    from gateway.platforms import base
    preview = hasattr(base.ExecApprovalPrompt, "kind")
    label = "**文件写入预览**" if preview else "**完整命令**"
    scope = next(e["content"] for e in prompt["elements"] if label in e.get("content", ""))
    def plain(value):
        return html.unescape(re.sub(r"\\([\\`*_{}\[\]()#+.!|>\-])", r"\1", value))
    visible = plain(scope.split(label + "\n", 1)[1].split("\n\n", 1)[0])
    if preview:
        rows = visible.splitlines()
        assert rows[0] in {f"write_file {path.absolute()}", f"write_file {path}"}, visible
        assert rows[-1] == "test-" + choice, visible
    else:
        assert visible in {f"<write to {path.absolute()}>", f"<write to {path}>"}, visible
    if hasattr(approval_actor, "audience_line"):
        audience = approval_actor.audience_line({"chat_type": "group", "requester_name": "Lab sender",
                                                "approvers": [], "approvers_only": False})
        if audience == "Who can answer: Lab sender, a listed approver or an admin.":
            audience = "可回应者：Lab sender、列出的审批人或管理员。"
        assert audience and audience in plain(scope), plain(scope)
    assert not path.exists()
    wrong = await peer.link.send(card_action(valid, "lab_group", "intruder"))
    assert "card" not in wrong and not path.exists()
    peer_denied = await peer.link.send(card_action(valid, "lab_group", "member-b"))
    assert "card" not in peer_denied and not path.exists()
    result = await peer.link.send(card_action(valid, "lab_group", "member-a"))
    assert "card" in result, list(result)
    assert "card" not in await peer.link.send(card_action(other, "lab_group", "member-a"))
    after = await reply(peer, "answer-lab-" + choice)
    assert path.exists() == (choice == "approve_once")
    if path.is_file():
        assert path.read_text() == "test-" + choice
    assert "card" not in await peer.link.send(card_action(valid, "lab_group", "member-a"))
    assert after.kind == "interactive"
    assert "write_file" in after.content and "执行过程" in after.content
    assert "↑640" in after.content and "↓48" in after.content
    if sys.argv[3] == "approval-activity":
        added = [m.content for mid, m in peer.messages.items() if mid not in previous]
        assert len(added) == 3 and not any("实时思考" in c or "核对测试清单" in c for c in added)
        if os.environ.get("HFC_LAB_SINGLE_LINE") == "1":
            [preamble] = [c for c in added if "状态更新" in c]
            assert "header" not in json.loads(preamble) and "turn_status" in preamble
            assert "已完成" not in preamble
            if choice == "deny":
                assert "已答复 · 已选拒绝" in after.content and "已完成" not in after.content
            else:
                assert "已完成" in after.content and "已选拒绝" not in after.content
        else:
            [preamble] = [c for c in added if "Hermes Agent · 状态更新" in c]
        assert "hermes_action" not in preamble and "↑" not in preamble
        if choice == "approve_once":
            assert "等待审批" not in preamble and "本次工具调用触发了审批。" in preamble
        else:
            assert "⏸ 等待审批中..." in preamble
    else:
        assert sum("before-" + choice in m.content for m in peer.messages.values()) == 1
    peer.choice = ""


async def activity(runtime):
    async with Peer() as peer:
        peer.choice = "lab-visible"
        async with gateway(peer, runtime):
            await peer.link.message("member-a", "one-timeline")
            await peer.link.message("member-a", "one-timeline")
            final = await reply(peer, "answer-lab-lab-visible")
            await asyncio.sleep(0.65)  # also cover any pending trailing preview
            assert final.kind == "interactive" and final.threaded
            assert len(peer.messages) == 1 and len(peer.calls) == 2 and peer.docs == ["lab-visible"]
            assert not peer.uuid_conflicts and peer.answers() == ["answer-lab-lab-visible"]
            assert all(v in final.content for v in ("执行过程", "✓", "feishu_doc_read", "↑530", "↓36"))
            if os.environ.get("HFC_LAB_SINGLE_LINE") == "1":
                card = json.loads(final.content)
                assert "header" not in card
                state, answer, *rules, panel, footer = card["body"]["elements"]
                mist = os.environ.get("HFC_LAB_MIST") == "1"
                title = "<text_tag color='green'>已完成</text_tag>" if mist else "**已完成**"
                assert state["element_id"] == "turn_status" and title in state["columns"][0]["elements"][0]["content"]
                assert answer["element_id"] == "main_content"
                assert [r["tag"] for r in rules] == ([] if mist else ["hr"])
                assert "1 次工具调用" in panel["header"]["title"]["content"]
                assert panel["expanded"] is False and len(panel["elements"]) == 1
                assert footer["content"].replace("\u00a0", " ") == "hfc-lab\u3000↑530 · ↓36\u3000ctx 320/128k <1%"
            else:
                assert "ctx 320/128k" in final.content
            assert not any(v in final.content for v in ("核对测试清单", "归纳测试结果", "mock-document-ok"))
            cache = (Path("state/hfc6-display/receipts.sqlite")).read_bytes()
            assert not any(v.encode() in cache for v in ("核对测试清单", "归纳测试结果", "only-a-synthetic-secret",
                                                       "answer-lab-lab-visible", "mock-document-ok"))
            assert sql("SELECT state FROM delivery_obligations") == [("delivered",)]
        print(json.dumps({"model_calls": 2, "one_card": True, "tool_calls": 1, "live_iterations": 2,
                          "tool_running": True, "tool_completed": True, "input_tokens": 530,
                          "output_tokens": 36, "last_context": 320, "context_limit": 128000,
                          "live_redacted": True, "no_reasoning_in_receipt": True}))


async def controls(runtime):
    async with Peer() as peer:
        async with gateway(peer, runtime):
            for order, key in enumerate(("lab-visible", "lab-denied"), 1):
                peer.choice = key
                await peer.link.message("member-a", "read-" + key)
                m = await reply(peer, "answer-lab-" + key)
                assert len(peer.calls) == order * 2
                assert peer.docs[-1] == key, len(peer.docs)
                result = next(x["content"] for x in reversed(peer.calls[-1]["messages"]) if x["role"] == "tool")
                assert ("mock-document-ok" if order == 1 else "1770032") in result
                assert m.threaded
            assert peer.docs == ["lab-visible", "lab-denied"]
            start = set(peer.messages)
            await peer.link.message("member-a", "pick-once", text="/model hfc-lab-alt --once")
            async with asyncio.timeout(40):
                while not set(peer.messages) - start:
                    peer.changed.clear()
                    await peer.changed.wait()
            await asyncio.sleep(0.4)
            assert len(peer.calls) == 4
            assert any("hfc-lab-alt" in m.content for k, m in peer.messages.items() if k not in start)
            route = []
            for key in ("long", "reset"):
                peer.choice = key
                peer.asked.add(key)
                await peer.link.message("member-a", "route-" + key)
                m = await reply(peer, "answer-lab-" + key)
                assert m.threaded
                route.append(peer.calls[-1]["model"])
                if key == "long":
                    body = json.loads(m.content)
                    expected = "answer-lab-long " + ("完整保留" * 900) + " lab-end"
                    if sys.argv[2] == "enhanced":
                        assert m.kind == "interactive"
                        if os.environ.get("HFC_LAB_SINGLE_LINE") == "1":
                            assert "header" not in body and "已完成" in m.content
                        else:
                            assert body["header"]["title"]["content"] == "Hermes Agent · 已完成"
                        elements = answer_elements(body)
                        assert all(e["tag"] == "markdown" for e in elements)
                        assert "".join(e["content"] for e in elements) == expected
                    else:
                        assert m.kind == "text" and body["text"] == expected
                    kind = m.kind
            assert route == ["hfc-lab-alt", "hfc-lab"]
            # No interim-only placeholder, but a literal check-mark answer
            # supplied by the model must still arrive exactly once.
            assert not any("✅" in m.content for m in peer.messages.values())
            peer.choice = "emoji"
            peer.asked.add("emoji")
            await peer.link.message("member-a", "literal-symbol")
            emoji = await reply(peer, "✅")
            assert emoji.kind == kind and emoji.threaded
        assert len(peer.calls) == 7 and not peer.uuid_conflicts
        assert sum("answer-lab-" in r.content for r in peer.messages.values()) == 4
        assert sum("lab-end" in r.content for r in peer.messages.values()) == 1
        print(json.dumps(dict(mode=sys.argv[3], phase=sys.argv[2], calls=len(peer.calls),
                              docs=len(peer.docs), route=route, complete=True, long_chars=len(expected),
                              long_kind=kind, denied_read_reported=True, answers=5, literal_check_mark=1)))


async def wire_cases(runtime):
    async with Peer() as peer:
        async with gateway(peer, runtime):
            for i, choice in enumerate(("control", "reject", "timeout", "followup"), 1):
                peer.choice = choice
                peer.asked.add(choice)
                who = "member-b" if choice in ("reject", "timeout") else "member-a"
                await peer.link.message(who, "question-" + choice)
                m = await reply(peer, "answer-lab-" + choice)
                assert len(peer.calls) == i
                assert m.threaded and m.anchor in ("om_lab_root", "om_ws_question-" + choice), (choice, m.anchor)
                assert m.kind == "text" if choice == "reject" else m.kind == "interactive"
            assert peer.injected == {"reject", "timeout"}
            await asyncio.sleep(0.3)
        assert not peer.uuid_conflicts
        assert sum("answer-lab-" in x.content for x in peer.messages.values()) == 4
        states = sql("SELECT content,state,attempts FROM delivery_obligations WHERE content LIKE 'answer-lab-%'")
        assert len(states) == 4 and all(state == "delivered" for _, state, _ in states), states
        before = list(peer.attempts)
        peer.prepare_restart()
        async with gateway(peer, runtime):
            await competitor(peer.domain)
            await peer.link.message("member-b", "question-timeout")
            await asyncio.sleep(0.4)
        assert peer.attempts == before and len(peer.calls) == 4
        print(json.dumps({"phase": "wire", "calls": len(peer.calls), "ledger_delivered": len(states),
                          "extra_sends_on_restart": 0,
                          "threaded": True, "ack_loss": 1, "invalid_card": 1, "native_answers": 1,
                          "interactive_answers": 3, "sessions": len(sql("SELECT DISTINCT session_id FROM messages"))}))


async def exercise(runtime):
    phase = sys.argv[2]
    enhanced = phase == "enhanced"
    async with Peer() as peer:
        async with gateway(peer, runtime):
            await competitor(peer.domain)
            prior = [r[0] for r in sql("SELECT content FROM messages WHERE role='assistant' "
                                      "AND content LIKE 'answer-lab-%' ORDER BY id")]
            await peer.link.message("intruder", "outsider-" + phase)
            if prior:
                await peer.link.message("member-a", "connected-baseline")
            await peer.link.message("member-a", "connected-" + phase)
            await peer.link.message("member-a", "connected-" + phase)
            m = await reply(peer, "answer-lab-" + phase)
            assert len(peer.calls) == 1
            history = peer.calls[0]["messages"]
            assert all(any(x["role"] == "assistant" and txt in str(x["content"]) for x in history)
                       for txt in prior), len(prior)
            assert "connected-" + phase in str(history[-1]["content"])
            assert not any("outsider-" in str(x["content"]) for x in history)
            assert m.kind == "interactive" if enhanced else m.kind in {"post", "text"}
            if enhanced:
                context = "ctx\u00a0210/128k" if os.environ.get("HFC_LAB_SINGLE_LINE") == "1" else "ctx 210/128k"
                assert "↑210" in m.content and "↓12" in m.content and context in m.content
            if enhanced:
                assert m.anchor == "om_lab_root" and m.threaded
                await permission(peer, "approve_once")
                await permission(peer, "deny")
                assert Path("writes").read_text().splitlines() == ["approve_once.hfc6"]
                assert len(peer.calls) == 5 and all(c.get("stream") for c in peer.calls)
                assert not sql("SELECT 1 FROM delivery_obligations WHERE content LIKE 'before-%'")
                assert len(sql("SELECT 1 FROM delivery_obligations WHERE content LIKE 'answer-lab-%' "
                               "AND state='delivered'")) >= 3
            await asyncio.sleep(0.4)
        sessions = sql("SELECT COUNT(DISTINCT session_id) FROM messages WHERE role='assistant'")
        assert sessions == [(1,)]
        answers = sum("answer-lab-" in msg.content for msg in peer.messages.values())
        cards = sum(msg.kind == "interactive" for msg in peer.messages.values())
        assert answers == (3 if enhanced else 1) and not peer.uuid_conflicts
        assert cards == (7 if enhanced else 0), cards
        assert all("outsider-" not in msg.content for msg in peer.messages.values())
        print(json.dumps({"phase": phase, "calls": len(peer.calls), "count": len(peer.messages),
                          "registration": getattr(peer, "registration", None),
                          "answer_copies": answers, "interactive": cards,
                          "other_messages": len(peer.messages) - (7 if enhanced else 1),
                          "earlier_answers_in_context": len(prior), "sessions": sessions[0][0],
                          "connections": peer.link.links, "close": peer.link.sock.close_code,
                          "competitor_refused": True, "duplicate_ingress_ignored": True,
                          "approval_cases": ["approve_once", "deny"] if enhanced else [],
                          "member_b_refused": True if enhanced else None,
                          "protected_writes": int(enhanced)}))


def sql(command):
    uri = (Path(os.environ["HERMES_HOME"]) / "state.db").as_uri() + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    try:
        return db.execute(command).fetchall()
    finally:
        db.close()


def ledger():
    return sql("SELECT state, attempts, owner_pid FROM delivery_obligations "
               "WHERE content='answer-lab-enhanced'")


async def stream_crash(runtime):
    async with Peer() as peer:
        peer.hold = True
        async with gateway(peer, runtime, crash=True) as proc:
            await peer.link.message("member-a", "real-stream-crash")
            await asyncio.wait_for(peer.accepted.wait(), 30)
            async with asyncio.timeout(7):
                while not sql("SELECT 1 FROM messages WHERE role='assistant' AND content='answer-lab-enhanced'"):
                    await asyncio.sleep(.04)
            assert len(peer.calls) == 1
            assert ledger() == [("attempting", 0, proc.pid)], ledger()
            assert len(peer.attempts) == 1
            assert peer.attempts[0][0] == ("PATCH" if sys.argv[3] == "stream-patch" else "POST")
            proc.kill()
            await proc.wait()
            assert proc.returncode == -signal.SIGKILL
            peer.release.set()
        peer.hold = False
        peer.prepare_restart()
        async with gateway(peer, runtime) as replacement:
            await competitor(peer.domain)
            async with asyncio.timeout(10):
                while ledger() != [("delivered", 1, replacement.pid)]:
                    await asyncio.sleep(0.1)
            assert len(peer.calls) == 1
            visible = [m for m in peer.messages.values() if "answer-lab-" in m.content]
            assert len(visible) == 1 and visible[0].threaded and visible[0].anchor == "om_lab_root"
            assert not peer.uuid_conflicts and peer.answers() == ["answer-lab-enhanced"]
            assert len(peer.attempts) == 2 and peer.attempts[0] == peer.attempts[1]
        print(json.dumps({"mode": sys.argv[3], "connections": 2, "answer_copies": len(visible),
                          "model_calls": len(peer.calls), "messages": len(peer.messages),
                          "original_attempt": True, "reclaimed_and_confirmed": True,
                          "identical_requests": len(peer.attempts), "method": peer.attempts[0][0],
                          "admission_after_crash": sql("SELECT status FROM session_admissions")[0][0]}))
