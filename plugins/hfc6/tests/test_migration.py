import asyncio
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import build


class Migration(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        temp = cls.enterClassContext(tempfile.TemporaryDirectory())
        with patch.object(build, "upstream_files", return_value={"plugin.yaml": b"provides_tools: []"}):
            build.build(Path(temp), Path(temp) / "hfc-feishu")
        cls.enterClassContext(patch.dict(sys.modules))
        for name in list(sys.modules):
            if name == "hfc-feishu" or name.startswith("hfc-feishu."):
                del sys.modules[name]
        cls.enterClassContext(patch.object(sys, "path", [temp, *sys.path]))
        cls.view = importlib.import_module("hfc-feishu.appearance")
        cls.delivery = importlib.import_module("hfc-feishu.delivery")
        cls.owner = cls.delivery.Owner("app", "p", "oc_1", "", "actor", "session", "om_x", "om_x")

    def test_segments(self):
        text = "\n\n".join(f"## 标题{i}\n" + "杉树" * 500 for i in range(15))
        raw = self.view.render(text, style={"over_limit": "segmented", "layout": "mist"})
        pages = json.loads(raw)
        self.assertTrue(2 <= len(pages) <= 5)
        for page in pages:
            self.assertLessEqual(len(page.encode()), 28000)
            self.assertEqual(json.loads(page)["schema"], "2.0")
        self.assertEqual(sum(str(json.loads(p)["body"]).count("杉树") for p in pages), 7500)
        self.assertIsNone(self.view.render(text * 10, style={"over_limit": "segmented"}))
        self.assertIsNone(self.view.render(text))
        self.assertIsNone(self.view.render(text, phase="stream", style={"over_limit": "segmented"}))

    def test_routes(self):
        settings = importlib.import_module("hfc-feishu.settings")
        source = {"card": {"layout": "mist", "native_tables": True},
                  "profiles": {"p": {"card": {"reading_preset": "focused", "native_tables": False},
                                     "bots": {"app": {"card": {"layout": "task", "timeline_expanded": True}}}}},
                  "bindings": {"default_delivery": {"group": "native"}, "card_chats": ["oc_1"]}}
        style, enabled = settings.resolve(source, "p", "app", "oc_1", "group")
        self.assertTrue(enabled)
        self.assertEqual(style["layout"], "task")
        self.assertFalse(style["native_tables"])
        self.assertTrue(style["timeline_expanded"])
        self.assertFalse(settings.resolve(source, "p", "app", "oc_2", "group")[1])
        self.assertTrue(settings.resolve(source, "p", "other", "oc_2", "p2p")[1])
        self.assertEqual(source["card"]["layout"], "mist")
        with self.assertRaises(ValueError):
            settings.resolve({"card": {"footer_fields": ["secret"]}}, "", "", "", "")

    def test_documented_emoji_theme_resolves_instead_of_dropping_every_card(self):
        # ``card.emoji_theme`` is documented in config_rules.DEFAULT_CONFIG and the README, and
        # render_options already normalizes it, but the native allowlist omitted it. Carrying the
        # key therefore raised "unsupported card field"; the adapter reads that as "no style" and
        # silently degraded every card in the profile to native text.
        settings = importlib.import_module("hfc-feishu.settings")
        for theme in ("classic", "lobster"):
            with self.subTest(theme=theme):
                style, enabled = settings.resolve({"card": {"emoji_theme": theme}},
                                                  "default", "app", "oc_1", "group")
                self.assertTrue(enabled)
                self.assertEqual(style["emoji_theme"], theme)
        # Cosmetic: an unknown or wrong-typed theme falls back to off and keeps the card.
        for value in ("classicc", "", None, 123):
            with self.subTest(value=value):
                style, enabled = settings.resolve({"card": {"emoji_theme": value}},
                                                  "default", "app", "oc_1", "group")
                self.assertTrue(enabled)
                self.assertEqual(style["emoji_theme"], "off")
        self.assertEqual(settings.validate({"emoji_theme": " OFF "})["emoji_theme"], "off")

    async def test_partial_delivery_reuses_nonce_and_cannot_fall_back(self):
        wire = importlib.import_module("hfc-feishu.wire")
        calls, accepted = [], {}
        async def write(owner, payload, target, nonce):
            calls.append((payload, target, nonce))
            if len(calls) == 2:
                return self.delivery.Receipt("rejected")
            return self.delivery.Receipt("confirmed", target or "om_" + str(len(calls)))
        batch = json.dumps(["one", "two", "three"])
        async def send():
            return await wire.send_pages(write, self.owner, batch, "om_first",
                                         "b4f4c30e-0c57-4ea8-b52d-7fefa42e0d38", accepted)
        self.assertEqual((await send()).state, "unknown")
        self.assertEqual((await send()).message_id, "om_first")
        self.assertEqual((await send()).message_id, "om_first")
        self.assertEqual([i[0] for i in calls], ["one", "two", "two", "three"])
        self.assertEqual(calls[1], calls[2])
        self.assertNotEqual(calls[1][2], calls[3][2])

    def test_form_inputs(self):
        forms = importlib.import_module("hfc-feishu.forms")
        choices = ("甲", "乙")
        self.assertEqual(json.loads(forms.answer(choices, {"hfc_multi": ["1", "0"], "hfc_other": "丙"})),
                         ["甲", "乙", "丙"])
        for bad in ([], ["1", "1"], ["-1"], [False], ["2"], ["0", "other"]):
            self.assertIsNone(forms.answer(choices, {"hfc_multi": bad}))
        self.assertIsNone(forms.answer(choices, {"hfc_other": "a" * 5000}))
        done = forms.settled_form({"question": '请选择 Reply "skip" to skip this question.'},
                                  "✅ answered: 乙", "grey")
        self.assertNotIn("skip", str(done))
        self.assertIn("已回答：乙", str(done))
        raw = forms.build_form("请选择", choices, "abc", "key", False)
        self.assertIn("multi_select_static", str(raw))
        select = raw["elements"][1]["elements"][0]
        self.assertEqual([x["text"]["content"] for x in select["options"]], ["甲", "乙"])
        self.assertEqual([x["value"] for x in select["options"]], ["0", "1"])
        self.assertNotIn("multi_select_static", str(forms.build_form("请选择", choices, "abc", "key", True)))

    def test_localized_review_preserves_unknown_policy_and_targets(self):
        view = self.view
        actor = "ou_" + "a" * 32
        line = f"Who can answer: {actor}, a listed approver or an admin."
        self.assertNotIn(actor, view._audience(line))
        self.assertIn("发起人", view._audience(line))
        self.assertEqual(view._audience("Different policy"), "Different policy")
        self.assertIn("5 分钟", view._deadline("If you don't answer within 5 minutes it will NOT run."))
        self.assertEqual(view._deadline("Never"), "Never")
        reason = ("Write to protected agent-instruction file(s): check.hfc6. "
                  "These files steer future agent behavior; approval is always required (not bypassed by auto-approve).")
        self.assertIn("受保护", view._reason("write_file (new file) /x/check.hfc6", reason))
        self.assertEqual(view._reason("cmd", reason + " other"), reason + " other")

    async def test_navigation_only_from_confirmed_message_in_exact_topic(self):
        from types import SimpleNamespace as Box
        from unittest.mock import AsyncMock
        from dataclasses import replace
        wire = importlib.import_module("hfc-feishu.wire")
        owner = replace(self.owner, thread="omt_abc")
        item = Box(message_id="om_next", chat_id=owner.chat, thread_id=owner.thread,
                   thread_message_position=22, deleted=False, msg_type="interactive")
        response = Box(data=Box(items=[item]))
        adapter = Box(_client=Box(im=Box(v1=Box(message=Box(get=object())))), _app_id=owner.app,
                      _domain_name="feishu", _build_get_message_request=str,
                      _response_succeeded=bool, _run_blocking=AsyncMock(return_value=response))
        lookup = wire.CardWire(adapter).navigation
        self.assertIn("thread_position=22", (await lookup(owner, "om_next")).url)
        for field, wrong in (("message_id", "om_other"), ("chat_id", "oc_other"),
                             ("thread_id", "omt_other"), ("deleted", True), ("msg_type", "text")):
            with patch.object(item, field, wrong):
                self.assertIsNone(await lookup(owner, "om_next"))
        adapter._run_blocking.side_effect = TimeoutError
        self.assertIsNone(await lookup(owner, "om_next"))

    def test_terminal_closures_never_claim_answer(self):
        for kind, expected in (("failure", "处理失败"), ("cancelled", "已取消"), ("future", "未确认")):
            raw = self.view.closure(kind)
            self.assertIn(expected, raw)
            self.assertNotIn("已完成", raw)

    async def test_completion_is_opt_in_confirmed_once_and_scoped(self):
        from unittest.mock import AsyncMock
        from types import SimpleNamespace
        manager = importlib.import_module("hfc-feishu.management")
        settings = importlib.import_module("hfc-feishu.settings")
        slot = self.delivery.Slot(self.owner, "stream", 0, lambda: 20)
        adapter = SimpleNamespace(_app_id=self.owner.app, _send_raw_message=AsyncMock())
        slot.message_id = "om_final"
        slot.closed, slot.sealed_seconds = True, 19
        await manager.notify_completion(adapter, slot, "success")
        adapter._send_raw_message.assert_not_awaited()
        slot.style = settings.resolve({"card": {"completion_notify": {
            "enabled": True, "min_duration_seconds": 20}}}, "p", "app", "oc_1", "group")[0]
        await manager.notify_completion(adapter, slot, "success")
        slot.sealed_seconds = 20
        for reason in ("cancelled", "failure", "unknown"):
            await manager.notify_completion(adapter, slot, reason)
        for key in ("native", "preface", "pending", "handed_off", "boundary"):
            setattr(slot, key, True)
            await manager.notify_completion(adapter, slot, "success")
            setattr(slot, key, False)
        adapter._send_raw_message.assert_not_awaited()
        adapter._send_raw_message.side_effect = TimeoutError()
        await asyncio.gather(*(manager.notify_completion(adapter, slot, "success") for _ in range(2)))
        adapter._send_raw_message.assert_awaited_once()
        kw = adapter._send_raw_message.await_args.kwargs
        self.assertEqual((kw["reply_to"], kw["chat_id"]), ("om_final", self.owner.chat))
        self.assertNotEqual(kw["uuid_value"], slot.nonce)
        for bad in ("no", {"enabled": 1}, {"enabled": True, "min_duration_seconds": -5}):
            with self.assertRaises(ValueError):
                settings.validate({"completion_notify": bad})

    def test_notices_and_management(self):
        from types import SimpleNamespace
        manager = importlib.import_module("hfc-feishu.management")
        kind = next(iter(manager.SUPPRESSIBLE_NOTICE_KINDS))
        self.assertIsNone(manager.notice_kind({"notice_kind": kind}))
        self.assertIsNone(manager.notice_kind({"notice_kind": [], "system_notice": True}))
        self.assertIsNone(manager.notice_kind({"notice_kind": kind, "system_notice": True, "notify": True}))
        self.assertEqual(manager.notice_kind({"system_notice": True, "notice_kind": kind}), kind)
        calls = {}
        def register(name, handler, **opts):
            calls[name] = handler
        ctx = SimpleNamespace(register_command=register, register_hook=register, register_platform=register)
        registry = {"feishu": SimpleNamespace(adapter_factory=int)}
        manager.register(ctx, registry, int, {"card": {"layout": "mist", "suppressed_notice_kinds": [kind]}})
        self.assertIn("mist", calls["hfc"]("status"))
        self.assertIn("静默 1 类", calls["hfc"]("monitor"))
        self.assertIn("配置有效", calls["hfc"]("doctor"))
        registry.clear()
        self.assertIn("冲突", calls["hfc"]("status"))

    def test_clarify_uses_the_original_request_and_only_one_live_form(self):
        from types import SimpleNamespace as Box
        from unittest.mock import Mock
        forms = importlib.import_module("hfc-feishu.forms")

        class Entry:
            session_key = "s"
            multi_select = True
            question = "城市"
            choices = ["广州", "深圳"]

        entry = Entry()
        pending = Mock(return_value=entry)
        claim = Mock(return_value=True)
        authority = Box(get_pending=pending, resolve_gateway_clarify=claim)
        refusal = Mock(return_value=("", None))
        cards = Box(validate_card_action=lambda *args, **kw: ("a", "c", "", "", ""),
                    operator_refusal=refusal)
        modules = {"hfc-feishu.upstream.cards": cards, "tools": Box(clarify_gateway=authority),
                   "tools.clarify_gateway": authority, "gateway.approval_actor": Box(
                       clarify_refusal=lambda *a, **kw: None, refusal_text=str)}
        with patch.dict(sys.modules, modules):
            self.assertIsNone(forms.project("id", "different", "城市"))
            _, binding = forms.project("id", "s", "城市")
            state = dict(binding, session_key="s", question="城市")
            adapter = Box(_clarify_state={"id": state}, _card_response=lambda body=None: body,
                          _card_toast=str, _settled_clarify_card=lambda *_: "done", config=Box(extra={}))
            event = Box(action=Box(form_value={"hfc_multi": ["1"], "hfc_other": "珠海"}))
            def act(name, key=None):
                return forms.respond(adapter, event, state, {"clarify_id": "id",
                    "hfc_key": key or state["hfc_key"], "hermes_clarify_action": name})
            refusal.return_value = ("forbidden", None)
            self.assertEqual(act("submit"), "forbidden")
            refusal.return_value = ("", None)
            key = state["hfc_key"]
            self.assertNotIn("multi_select_static", str(act("pause")))
            self.assertIsNone(act("submit"))
            self.assertIn("multi_select_static", str(act("resume")))
            self.assertIn("最新", act("submit", key))
            for malformed in [(0,), (0, "future"), {}, (0, float("nan"))]:
                entry.wait_window = malformed
                self.assertIn("失效", act("submit"))
            claim.assert_not_called()
            entry.wait_window = (0, 1)
            self.assertIn("失效", act("submit"))
            entry.wait_window = None
            pending.return_value = Entry()
            self.assertIn("失效", act("submit"))
            claim.assert_not_called()
            pending.return_value = entry
            claim.side_effect = TimeoutError()
            self.assertIn("未确认", act("submit"))
            self.assertIs(adapter._clarify_state["id"], state)
            claim.side_effect = None
            claim.reset_mock()
            self.assertEqual(act("submit"), "done")
            self.assertIn("失效", act("submit"))
            claim.assert_called_once_with("id", json.dumps(["深圳", "珠海"], ensure_ascii=False))

    async def test_motion_confirmation_unknown_and_terminal_replay(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from uuid import uuid4
        motion = importlib.import_module("hfc-feishu.motion")
        receipt = self.delivery.Receipt
        im = AsyncMock(side_effect=[receipt("unknown"), receipt("confirmed", "om_main")])
        route = SimpleNamespace(write=im, adapter=None)
        wire = motion.Motion(route, self.owner, str(uuid4()))
        calls = []
        async def request(method, path, *, token, json_body):
            calls.append((method, path, json_body))
            return {"data": {"card_id": "id_1"}}
        wire._request_json = request
        text = self.view.render("正在检查", phase="stream")
        args = (self.owner, text, "", wire.nonce)
        self.assertEqual((await wire.preview(*args)).state, "unknown")
        self.assertEqual((await wire.preview(*args)).message_id, "om_main")
        self.assertEqual(im.await_args_list[0], im.await_args_list[1])
        self.assertEqual(len(calls), 1)
        self.assertEqual(json.loads(im.await_args.args[1])["data"]["card_id"], "id_1")
        await wire.preview(self.owner, self.view.render("正在检查内容", phase="stream"), "om_main", wire.nonce)
        snapshot = wire.freeze()
        self.assertTrue(snapshot)
        answer = self.view.render("完成")
        result = await wire.finish(self.owner, answer, "om_main", wire.nonce)
        self.assertEqual(result.message_id, "om_main")
        self.assertEqual(wire.freeze(), snapshot)
        self.assertEqual(calls[-2][0], "PATCH")
        self.assertEqual(calls[-1][0], "PUT")
        self.assertFalse(json.loads(calls[-1][2]["card"]["data"])["config"]["streaming_mode"])
        restored = motion.Motion.restore(route, self.owner, "om_main", wire.nonce, snapshot)
        restored._request_json = request
        await restored.finish(self.owner, answer, "om_main", wire.nonce)
        self.assertEqual(calls[-2:], calls[-4:-2])
        self.assertEqual(im.await_count, 2)
        self.assertEqual((await restored.finish(self.owner, answer, "om_foreign", wire.nonce)).state, "unknown")
        self.assertEqual(im.await_count, 2)

    async def test_motion_only_falls_back_before_ownership(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from uuid import uuid4
        motion = importlib.import_module("hfc-feishu.motion")
        im = AsyncMock(return_value=self.delivery.Receipt("confirmed", "om_single"))
        wire = motion.Motion(SimpleNamespace(write=im, adapter=None), self.owner, str(uuid4()))
        wire._request_json = AsyncMock(side_effect=TimeoutError())
        body = self.view.render("预览", phase="stream")
        await wire.preview(self.owner, body, "", wire.nonce)
        im.assert_awaited_once_with(self.owner, body, "", wire.nonce)
        self.assertIsNone(wire.freeze())
        await wire.finish(self.owner, self.view.render("完整答案"), "om_single", wire.nonce)
        self.assertEqual(im.await_count, 2)

    async def test_attachment_results_are_advisory_not_delivery_retries(self):
        from types import SimpleNamespace as Box
        from unittest.mock import AsyncMock
        module = importlib.import_module("hfc-feishu.attachments")
        received = []
        results = (Box(success=True, message_id="om_media"), Box(success=False, error="file /private/ref"))
        async def native(event, bundle, meta, *, anything_sent, record_delivery):
            for result in results:
                record_delivery(result)
            return 42
        event = Box(message_id="om_source", source=Box(thread_id="thread", chat_id="chat", profile="profile"))
        bundle = Box(images=["private-url"], media_files=[("/private/path", True)], local_files=[], staging_failed=True)
        send = AsyncMock(side_effect=TimeoutError())
        for _ in range(2):
            self.assertEqual(await module.observe(native, send, "app", (event, bundle, {}),
                {"anything_sent": True, "record_delivery": received.append}), 42)
        self.assertEqual(received, list(results) * 2)
        kw = send.await_args.kwargs
        self.assertEqual(send.await_args_list[0], send.await_args_list[1])
        self.assertEqual(kw["metadata"], {"thread_id": "thread"})
        self.assertEqual(kw["reply_to"], "om_source")
        self.assertIn("确认 1", json.loads(kw["payload"])["text"])
        self.assertIn("未确认 1", json.loads(kw["payload"])["text"])
        self.assertNotIn("private", kw["payload"])
        self.assertIn("准备失败", json.loads(kw["payload"])["text"])

    def test_legacy_preview_drops_credentials_and_resolves_bot_alias(self):
        settings = importlib.import_module("hfc-feishu.settings")
        source = {"card": {"interaction_mode": "auto", "title": "secret", "native_tables": False},
                  "bots": {"items": {"alias": {"app_id": "app", "app_secret": "secret",
                                             "card": {"native_tables": True}}}}}
        result = settings.preview_v5(source, app="app")
        self.assertEqual(result["card"], {"native_tables": True})
        self.assertNotIn("secret", str(result))
        self.assertFalse(settings.preview_v5(source, app="other")["card"]["native_tables"])
        self.assertEqual(source["card"]["title"], "secret")
        source["bots"]["items"]["duplicate"] = {"app_id": "app"}
        with self.assertRaises(ValueError):
            settings.preview_v5(source, app="app")

    async def test_motion_continuation_accepts_only_confirmed_navigation(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from uuid import uuid4, uuid5
        motion = importlib.import_module("hfc-feishu.motion")
        im = AsyncMock(return_value=self.delivery.Receipt("confirmed", "om_second"))
        key = uuid4()
        item = motion.Motion.restore(SimpleNamespace(write=im), self.owner, "om_main", str(key), ("id_1", 3, True))
        second = str(uuid5(key, "1"))
        self.assertEqual((await item.finish(self.owner, "link", "om_second", second)).state, "unknown")
        await item.finish(self.owner, "next", "", second)
        self.assertEqual((await item.finish(self.owner, "link", "om_second", second)).state, "confirmed")
        self.assertEqual((await item.finish(self.owner, "link", "om_wrong", second)).state, "unknown")
        self.assertEqual(im.await_count, 2)
