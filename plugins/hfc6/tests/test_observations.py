"""Only official, turn-scoped display observations may enter an HFC card."""
from dataclasses import replace
import importlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import build


def flatten(node):
    if isinstance(node, dict):
        for k, child in node.items():
            if k == 'content' and isinstance(child, str):
                yield child
            else:
                yield from flatten(child)
    elif isinstance(node, list):
        for child in node:
            yield from flatten(child)


class ObservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        target = temp / "hfc-feishu"
        with patch.object(build, "upstream_files", return_value={
                "plugin.yaml": b"provides_tools: []\nprovides_hooks: []\n"}):
            build.build(temp, target)
        target.rename(temp / "lab_display")
        cls.enterClassContext(patch.object(sys, "path", [str(temp), *sys.path]))
        cls.view = importlib.import_module("lab_display.appearance")
        cls.obs = importlib.import_module("lab_display.observations")
        cls.facts = importlib.import_module("lab_display.facts")
        cls.delivery = importlib.import_module("lab_display.delivery")
        cls.manifest = (temp / "lab_display/plugin.yaml").read_text()

    def setUp(self):
        self.owner = self.delivery.Owner("bot", "work", "room", "thread", "member", "shared", "om_a", "om_root")
        self.options = self.obs.Options(tools="full", live_tools=True, reasoning=True)
        self.turn = self.obs.Turn(self.options)
        self.ids = dict(turn_id="turn", session_id="session", task_id="session")
        self.begin()

    def emit(self, kind, /, **kwargs):
        self.turn.observe(self.owner, "session", kind, {**self.ids, **kwargs})

    def begin(self, **kwargs):
        self.emit("pre_llm_call", platform="feishu", **kwargs)

    def api(self, rid="api", **changes):
        data = dict(platform="feishu", api_request_id=rid, model="demo", provider="custom",
                    usage={"prompt_tokens": 1200, "output_tokens": 64}, context_length=128000)
        self.emit("post_api_request", **{**data, **changes})

    def tool(self, status="", call="one", **changes):
        data = dict(tool_name="read_file", tool_call_id=call, api_request_id="api",
                    args={"path": "private-path"}, result="private-result")
        if status:
            data.update(status=status, duration_ms=42)
        self.emit("post_tool_call" if status else "on_tool_start", **{**data, **changes})

    def delta(self, text, iteration=1, **changes):
        self.emit("on_stream_delta", **{**dict(surface="feishu", kind="reasoning", iteration=iteration,
                                              delta=text), **changes})

    def body(self, text="", *, final=False):
        info = self.turn.snapshot(self.owner, final=final)
        return self.view.render(text, seconds=4, phase="final" if final else "stream", info=info)

    def test_clarify_boundary_does_not_seal_the_following_request(self):
        self.api()
        self.tool(tool_name="clarify")
        self.assertEqual(self.turn.snapshot(self.owner).tools[0].status, "running")
        self.tool("ok", tool_name="clarify")
        self.api("more")
        self.api("more")
        self.tool("error", tool_name="clarify")
        final = self.turn.snapshot(self.owner, final=True)
        self.assertEqual(final.tools[0].status, "success")
        self.assertEqual((final.input_tokens, final.output_tokens), (2400, 128))
        self.api("late")
        self.assertEqual(self.turn.snapshot(self.owner, final=True), final)

    def test_deny_choice_is_only_an_annotation_and_cannot_override_hermes(self):
        self.api()
        self.tool()
        self.turn.deny_click(self.turn.pending_tool())
        self.assertEqual(self.turn.snapshot(self.owner).tools[0].status, "running")
        self.tool("error")
        result = self.turn.snapshot(self.owner, final=True)
        self.assertEqual(result.tools[0].detail, "已选拒绝")
        self.assertEqual(result.tools[0].status, "failed")
        self.assertIn("已答复", self.view.render("ok", info=result, mist=True))
        self.assertEqual(self.facts.Facts.load(result.dump()), result)

    def test_optional_observers_follow_the_available_events(self):
        select = self.obs.available_hooks
        self.assertEqual(select(None, True), self.obs.HOOKS)
        self.assertEqual(select({"on_stream_delta", "post_api_request"}, True), ())
        partial = {"pre_llm_call", "on_tool_start", "post_api_request", "on_stream_delta"}
        self.assertEqual(select(partial, False), ("pre_llm_call", "post_api_request"))
        self.assertEqual(select(partial, True), ("pre_llm_call", "post_api_request", "on_stream_delta"))
        self.assertEqual(select({"pre_llm_call", "on_stream_delta"}, True), ("pre_llm_call",))
        self.assertIsNone(self.obs.register(object(), {}))

    def test_partial_registration_disables_orphaned_callbacks(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        callbacks = {}
        def register(name, callback):
            callbacks[name] = callback
            if name == "post_tool_call":
                raise ValueError("host removed optional hook")
            return name != "post_api_request"

        modules = {
            "gateway.display_config": SimpleNamespace(resolve_display_setting=lambda *a: None),
            "hermes_cli": SimpleNamespace(plugins=SimpleNamespace(VALID_HOOKS=self.obs.HOOKS)),
        }
        with patch.dict(sys.modules, modules):
            active = self.obs.register(SimpleNamespace(register_hook=register),
                                       {"plugins": {"stream_reasoning_deltas": True}})
        self.assertEqual(active, {"pre_llm_call"})
        scope = Mock()
        token = self.obs.CURRENT.set(scope)
        try:
            for callback in callbacks.values():
                callback(kind="reasoning")
            scope.feed.assert_called_once()
        finally:
            self.obs.CURRENT.reset(token)

    def test_registration_manifest(self):
        for name in ("pre_llm_call", "post_api_request", "on_tool_start", "post_tool_call", "on_stream_delta"):
            self.assertIn(name, self.manifest)
        self.assertNotIn("pre_send", self.manifest)

    def test_visible_thinking_is_live_only_and_never_becomes_the_answer(self):
        self.delta("should-never-be-a-delta", kind="text")
        self.delta("核对清单。 ")
        self.delta("api_key=")
        self.delta("abcdef9876")
        card = json.loads(self.body())
        visible = list(flatten(card))
        panel = next(e for e in card["body"]["elements"] if e["tag"] == "collapsible_panel")
        self.assertIs(panel["expanded"], False)
        self.assertIn("执行过程", " ".join(visible))
        self.assertIn("核对清单", " ".join(visible))
        self.assertNotIn("核对清单", card["config"]["summary"]["content"])
        self.assertNotIn("abcdef9876", str(card))
        self.assertNotIn("should-never", str(card))
        self.assertIsNone(self.view.render("", info=self.turn.snapshot(self.owner)))
        final = self.body("最终答复", final=True)
        self.assertNotIn("核对清单", final)
        self.assertIn("最终答复", final)
        self.assertEqual(final, self.view.render("最终答复", seconds=4))

    def test_live_thinking_cannot_address_the_room_or_style_the_card(self):
        self.delta("核对 <a")
        self.delta('t id=all></at> <font color="red">示例</font> [参考](https://example.org)\u202e')
        panel = next(e for e in json.loads(self.body())["body"]["elements"]
                     if e["tag"] == "collapsible_panel")
        text = next(line for line in flatten(panel) if "实时思考" in line)
        for forbidden in ("<at", "<font", "](https", "\u202e"):
            self.assertNotIn(forbidden, text)
        self.assertIn("核对", text)
        self.assertIn("示例", text)

    def test_only_exact_empty_tool_requests_can_explain_a_native_placeholder(self):
        counts = {"api_call_count": 1, "assistant_content_chars": 0, "assistant_tool_call_count": 1}
        self.api(**counts)
        self.assertTrue(self.turn.tool_only_before_prompt(self.owner))
        self.assertFalse(self.turn.tool_only_before_prompt(replace(self.owner, actor="elsewhere")))
        self.api("more", **dict(counts, api_call_count=2, assistant_content_chars=6))
        self.api("last", **dict(counts, api_call_count=3))
        self.assertFalse(self.turn.tool_only_before_prompt(self.owner))
        for change in ({"assistant_content_chars": False}, {"assistant_content_chars": None},
                       {"assistant_tool_call_count": 0}, {"api_call_count": 2}, {"api_request_id": ""}):
            self.turn = self.obs.Turn(self.options)
            self.begin()
            self.api(**{**counts, **change})
            self.assertFalse(self.turn.tool_only_before_prompt(self.owner))

    def test_v5_order_and_totals_are_from_observations(self):
        self.api()
        self.tool()
        self.assertIn("执行中", self.body())
        self.tool("ok")
        self.tool("ok")
        self.tool()
        self.tool("error", call="two")
        self.api("api-2", usage={"input_tokens": 400, "cache_read_tokens": 80, "output_tokens": 17})
        self.api("api-2", context_length=10)
        info = self.turn.snapshot(self.owner, final=True)
        self.assertEqual((info.input_tokens, info.output_tokens), (1680, 81))
        self.assertEqual((info.used, info.limit), (480, 128000))
        self.assertEqual([t.status for t in info.tools], ["success", "failed"])
        final = self.body("答复", final=True)
        self.assertNotIn("private-", final)
        self.assertIn("42ms", final)
        self.assertLess(final.index("#2"), final.rindex("#1"))
        self.assertIn("custom/demo", final)
        self.assertIn("↓81", final)
        self.assertIn("ctx", final)
        self.assertIn("答复", final)
        self.assertEqual(self.facts.Facts.load(info.dump()), info)
        self.assertNotIn("private", info.dump().decode())
        self.assertNotIn("session", info.dump().decode())

    def test_wrong_turn_owner_platform_and_child_never_take_over(self):
        for key in ("app", "profile", "chat", "thread", "actor", "session", "incoming"):
            other = replace(self.owner, **{key: "other"})
            self.turn.observe(other, "session", "post_api_request", dict(self.ids, api_request_id="api",
                              model="foreign", platform="feishu", usage={"prompt_tokens": 9, "output_tokens": 8}))
            self.assertIsNone(self.turn.snapshot(other))
        self.api(session_id="other")
        self.api(turn_id="other")
        self.api(task_id="child")
        self.api(platform="telegram")
        self.delta("wrong", surface="cli")
        self.tool("ok", api_request_id="other")
        self.assertIsNone(self.body())
        self.assertEqual(self.body("原文", final=True), self.view.render("原文", seconds=4))
        for attrs in (dict(parent_session_id="parent"), dict(session_id="other"), dict(sender_id="not-me")):
            self.turn = self.obs.Turn(self.options)
            self.begin(**attrs)
            self.api()
            self.assertIsNone(self.turn.snapshot(self.owner))

    def test_live_context_with_no_permission_or_outdated_iteration(self):
        self.turn = self.obs.Turn(self.obs.Options())
        self.begin()
        self.delta("hidden")
        self.api()
        self.tool("ok")
        self.assertIsNone(self.body())
        self.assertNotIn("read_file", self.body("ok", final=True))
        self.turn = self.obs.Turn(self.options)
        self.begin()
        self.delta("第二段", 2)
        self.delta("迟到", 1)
        self.assertNotIn("迟到", self.body())
        self.assertIn("第二段", self.body())

    def test_terminal_freeze_and_unattributed_holes(self):
        self.api()
        self.api("second", usage=None)
        info = self.turn.snapshot(self.owner, final=True)
        self.assertIsNone(info.input_tokens)
        self.assertIsNone(info.output_tokens)
        self.assertIsNone(info.used)
        self.tool("ok")
        self.delta("late")
        self.api("third")
        self.assertEqual(info, self.turn.snapshot(self.owner, final=True))
        self.assertIsNone(self.turn.snapshot(self.owner))
        self.turn = self.obs.Turn(self.options)
        self.begin()
        self.api()
        self.api("second", provider="other")
        mixed = self.turn.snapshot(self.owner, final=True)
        self.assertFalse(mixed.model or mixed.provider)
        self.assertEqual(mixed.input_tokens, 2400)
        self.assertIsNone(mixed.limit)

    def test_secrets_and_malformed_receipts(self):
        self.delta("private thought")
        self.api(response_model="sk-secret-123987654321", provider="https://bad/path?token=secret")
        self.tool("ok", tool_name="read_file<at id=all>", result="secret")
        final = self.body("答复", final=True)
        self.assertNotIn("private", final)
        self.assertNotIn("secret", final)
        self.assertNotIn("<at", final)
        for invalid in (b"", b"{}", b"[true]", b"null", b"[" * 4000, b"malformed", b"x" * 65000):
            self.assertIsNone(self.facts.Facts.load(invalid))

    def test_summary_does_not_name_a_live_tool_and_keeps_final_history(self):
        self.turn = self.obs.Turn(replace(self.options, tools="summary"))
        self.begin()
        self.api()
        self.tool()
        self.assertIn("执行中", self.body())
        self.assertNotIn("read_file", self.body())
        self.tool("ok")
        final = self.body("答复", final=True)
        self.assertIn("read_file", final)
        self.assertIn("42ms", final)

    def test_both_thinking_switches_required_and_no_reparse_of_native_frames(self):
        def settings(enabled, card, *, combined=False, native="off"):
            values = {"show_reasoning": combined, "tool_progress": native}
            return self.obs.Options.read({"plugins": {"stream_reasoning_deltas": enabled}},
                                         card, lambda conf, platform, key: values[key])

        on = {"show_reasoning": True, "tool_activity": "full"}
        self.assertEqual(settings(True, on), self.options)
        for disabled in (False, 1, "true", None):
            self.assertFalse(settings(disabled, on).reasoning)
            self.assertFalse(settings(True, dict(on, show_reasoning=disabled)).reasoning)
        self.assertFalse(settings(True, on, combined=True).reasoning)
        self.assertFalse(settings(True, on, native="all").live_tools)
        self.assertEqual(settings(False, {}).tools, "hidden")
        self.assertEqual(settings(False, {"tool_activity": "typo"}).tools, "hidden")
        self.turn = self.obs.Turn(settings(False, {}, native="all"))
        self.begin()
        self.api()
        self.tool("ok")
        literal = "第一段\n\n---\n📖 read_file example"
        self.assertEqual(self.body(literal), self.view.render(literal, phase="stream", seconds=4))
        self.assertIn("执行过程", self.body(literal, final=True))

    def test_incomplete_tool_and_another_request_reusing_its_id(self):
        self.api()
        self.tool("blocked")
        self.tool("ok")
        self.api("next")
        self.tool(api_request_id="next")
        result = self.body("不推测工具成功", final=True)
        self.assertIn("已中断", result)
        self.assertEqual([s.status for s in self.turn.snapshot(self.owner, final=True).tools],
                         ["cancelled", "running"])

    def test_bounds_and_lost_api_observation(self):
        self.delta("核对" * 10000)
        self.assertLessEqual(len(self.turn.snapshot(self.owner).thinking), 4096)
        self.api(api_call_count=2)
        for i in range(self.facts.MAX_STEPS + 1):
            self.tool("ok", call=str(i))
        info = self.turn.snapshot(self.owner, final=True)
        self.assertTrue(info.overflow)
        self.assertEqual(len(info.tools), self.facts.MAX_STEPS)
        self.assertIsNone(info.input_tokens)
        self.assertNotIn("核对", self.body("不会截断的结论", final=True))
        self.assertNotIn("↑", self.body("不会截断的结论", final=True))

    def test_redaction_on_assembled_window_and_combined_budget(self):
        self.delta("发起查询。Authorization: Bea")
        self.delta("rer sk-1234567890abcdefghijklmnop")
        self.assertNotIn("1234567890", self.body())
        self.api()
        self.tool("ok")
        text = "**清单完整**\n\n" + "条目" * 2900 + "最后一个条目"
        result = self.body(text, final=True)
        self.assertIn("最后一个条目", result)
        self.assertNotIn("**清单", json.loads(result)["config"]["summary"]["content"])

    def test_safe_fields_and_observed_rate(self):
        self.api(api_duration=2)
        self.api(api_duration=4)
        self.tool("error", args={"path": "secret", "limit": 30, "background": True},
                  error_type="TimeoutError", error_message="secret error")
        info = self.turn.snapshot(self.owner, final=True)
        self.assertEqual(info.rate, 32)
        self.assertEqual(self.facts.Facts.load(info.dump()), info)
        self.assertNotIn(b"secret", info.dump())
        raw = self.view.render("ok", info=info, style={"layout": "mist", "footer_fields": ["output_rate"]})
        self.assertIn("32 tok/s", raw)
        self.assertIn("超时", raw)
        self.assertNotIn("secret", raw)

    def test_safe_start_args_survive_a_sparse_tool_finish(self):
        self.api()
        self.tool(args={"background": True, "limit": 20, "path": "secret"})
        self.tool("error", error_type="TimeoutError")
        facts = self.turn.snapshot(self.owner, final=True)
        self.assertEqual(facts.tools[0].detail, "后台 · 上限 20 · 超时")
        self.assertEqual(self.facts.Facts.load(facts.dump()), facts)

    def test_quota_requires_an_exact_subscription_account(self):
        route = dict(model="gpt-5", provider="openai-codex", account_id="account")
        usage = dict(route, windows=[dict(label="primary", used_percent=14)])
        self.api(**route, subscription_usage=usage)
        self.assertEqual(self.turn.quota, "limit 86%")
        self.api("another", **route, subscription_usage=dict(usage, account_id="other"))
        self.assertFalse(self.turn.snapshot(self.owner, final=True).quota)
