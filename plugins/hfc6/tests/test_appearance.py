"""Exercise the packaged V5 renderer without installing either runtime."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build


def stock_prompt(choices=("once", "deny"), **changes):
    prompt = SimpleNamespace(command="python -m pytest tests", description="检查工作树",
                             smart_denied=False, text="official", request_id="fixture",
                             actions=[(key, key, "") for key in choices])
    vars(prompt).update(changes)
    buttons = [{"tag": "button", "type": "default", "text": {"tag": "plain_text", "content": key},
                "value": {"hermes_action": "deny" if key == "deny" else "approve_" + key,
                          "approval_id": 13}} for key in choices]
    return prompt, {"elements": [{"tag": "markdown", "content": prompt.text},
                                 {"tag": "action", "actions": buttons}]}


def all_buttons(node):
    if isinstance(node, dict):
        if node.get("tag") == "button":
            yield node
        for value in node.values():
            yield from all_buttons(value)
    elif isinstance(node, list):
        for item in node:
            yield from all_buttons(item)


class AppearanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = cls.enterClassContext(tempfile.TemporaryDirectory())
        bundle = Path(temp) / "hfc-feishu"
        with patch.object(build, "upstream_files", return_value={"plugin.yaml": b"provides_tools: []"}):
            build.build(Path(temp), bundle)
        cls.enterClassContext(patch.object(sys, "path", [temp, *sys.path]))
        cls.view = importlib.import_module("hfc-feishu.appearance")
        cls.facts = importlib.import_module("hfc-feishu.facts")
        cls.limit = importlib.import_module("hfc-feishu.display.card_limits")
        # The build verifies these original modules against the V5.0.42 pin.
        # Drive them directly, without reusing the adapter's options or session.
        cls.v5 = importlib.import_module("hfc-feishu.display.render")
        cls.session = importlib.import_module("hfc-feishu.display.session")
        cls.bundle = bundle

    def test_single_line_state_duration_and_no_empty_footer(self):
        for phase, status, color in (("stream", "执行中", "blue"), ("final", "已完成", "green"),
                                     ("preface", "状态更新", "blue")):
            for elapsed, value in ((0, ""), (6, "6s"), (83, "1m23s"), (3951, "1h5m51s")):
                with self.subTest(phase=phase, elapsed=elapsed):
                    raw = self.view.render("短答", phase=phase, seconds=elapsed, single_line=True)
                    card = json.loads(raw)
                    self.assertNotIn("header", card)
                    self.assertNotIn("Hermes Agent", raw)
                    row, answer = card["body"]["elements"]
                    self.assertEqual(row["tag"], "column_set")
                    self.assertEqual(row["flex_mode"], "none")
                    self.assertEqual(answer["text_size"], "normal")
                    self.assertEqual(answer["content"], "短答")
                    left, *rest = row["columns"]
                    self.assertEqual(left["elements"][0]["content"], f'<font color="{color}">**{status}**</font>')
                    self.assertEqual(left["elements"][0]["icon"]["color"], color)
                    self.assertEqual(left["elements"][0]["icon"]["tag"], "standard_icon")
                    self.assertEqual(left["elements"][0]["text_size"], "small")
                    self.assertEqual([c["elements"][0]["content"] for c in rest],
                                     [f'<font color="grey">{value}</font>'] if value else [])
                    self.assertEqual(self.limit.serialize_card_for_delivery(card), raw)

    def test_single_line_observed_reply_and_tool_detail(self):
        info = self.facts.Facts((self.facts.Step("read_file", "success", 34),) * 2,
                                "opencode-go/deepseek-v4.1-flash", "custom", 5749, 245, 3015, 1000000)
        raw = self.view.render("**核对结果**", seconds=6, info=info, single_line=True)
        card = json.loads(raw)
        row, answer, divider, panel, usage = card["body"]["elements"]
        self.assertEqual(card["config"]["summary"]["content"], "核对结果")
        self.assertEqual(answer["content"], "**核对结果**")
        self.assertEqual(divider["tag"], "hr")
        self.assertFalse(panel["expanded"])
        self.assertEqual(panel["header"]["icon_position"], "right")
        self.assertIn("执行过程", panel["header"]["title"]["content"])
        self.assertIn("2 次工具调用", panel["header"]["title"]["content"])
        self.assertNotIn("border", panel)
        second, first = panel["elements"]
        self.assertIn("#2", second["content"])
        self.assertIn("#1", first["content"])
        for hidden in ("custom", "opencode-go", "turn_details", "上下文", "3,015", "1,000,000"):
            self.assertNotIn(hidden, raw)
        self.assertEqual(usage["content"], '<font color="indigo">deepseek-v4.1-flash</font>'
                                           '\u3000↑5.7k\u00a0·\u00a0↓245\u3000ctx\u00a03k/1m\u00a0<1%')
        self.assertEqual(usage["text_size"], "notation")
        self.assertEqual(len(row["columns"]), 2)
        self.assertEqual(raw.count("6s"), 1)
        self.assertEqual(self.view.render("**核对结果**", seconds=6, info=self.facts.Facts.load(info.dump()),
                                          single_line=True), raw)

    def test_single_line_short_context_missing_data_and_small_counts(self):
        info = self.facts.Facts(model="model", provider="custom", used=832, limit=1000000,
                                input_tokens=832, output_tokens=28)
        raw = self.view.render("结果", info=info, single_line=True)
        self.assertNotIn("collapsible_panel", raw)
        self.assertIn("model\u3000↑832\u00a0·\u00a0↓28\u3000ctx\u00a0832/1m\u00a0<1%", raw)
        info = self.facts.Facts((self.facts.Step("read_file", "cancelled"),), used=18, limit=1000000)
        raw = self.view.render("已拒绝", info=info, single_line=True)
        self.assertIn("已取消", raw)
        self.assertIn("ctx\u00a018/1m\u00a0<1%", raw)
        for invalid in ("Unknown", "↑", "↓", "✓ **read_file**"):
            self.assertNotIn(invalid, raw)

    def test_footer_is_independent_of_the_timeline(self):
        for mist in (False, True):
            for tools in ((), (self.facts.Step("read_file", "success", 34),)):
                with self.subTest(mist=mist, tools=len(tools)):
                    info = self.facts.Facts(tools, "pool/lab/deepseek-v4.1-flash", "router",
                                            5749, 245, 67100, 1000000)
                    raw = self.view.render("结果", info=info, single_line=True, mist=mist)
                    elements = json.loads(raw)["body"]["elements"]
                    footer = elements[-1]
                    self.assertEqual(footer["element_id"], "footer")
                    self.assertEqual(footer["content"], '<font color="indigo">deepseek-v4.1-flash</font>'
                                                       '\u3000↑5.7k\u00a0·\u00a0↓245\u3000ctx\u00a067.1k/1m\u00a07%')
                    for forbidden in ("pool", "lab/", "router", "turn_details", "上下文", "67100"):
                        self.assertNotIn(forbidden, raw)
                    for value in ("deepseek", "↑", "↓", "67.1k/1m"):
                        self.assertEqual(raw.count(value), 1)
                    if tools:
                        self.assertEqual(len(elements[-2]["elements"]), 1)
                        if mist:
                            self.assertEqual(elements[-2]["background_color"], "grey-50")
                            self.assertEqual(elements[-2]["header"]["icon_position"], "left")
                            self.assertNotIn('"tag": "hr"', raw)
                    if mist:
                        self.assertIn("<text_tag color='green'>已完成</text_tag>", raw)

    def test_footer_missing_and_independent_observations(self):
        def contents(**values):
            raw = self.view.render("结果", info=self.facts.Facts(**values), single_line=True)
            tail = json.loads(raw)["body"]["elements"][-1]
            return tail.get("content") if tail.get("element_id") == "footer" else None

        self.assertEqual(contents(model="group/path/model-v2.1:free"), "model-v2.1:free")
        self.assertEqual(contents(model="vendor/Unknown", input_tokens=0, output_tokens=1, used=7, limit=0),
                         "↑0\u00a0·\u00a0↓1")
        self.assertIsNone(contents(model="vendor/", provider="custom", used=42))
        self.assertIsNone(contents(input_tokens=3, limit=100))
        for used, want in ((0, "0/500k 0%"), (25, "25/500k <1%"), (27100, "27.1k/500k 5%"),
                           (270000, "270k/500k 54%"), (500000, "500k/500k 100%")):
            self.assertEqual(contents(used=used, limit=500000), f"ctx {want}".replace(" ", "\u00a0"))

    def test_context_percent_uses_unrounded_occupancy(self):
        for mist in (False, True):
            for used, want in ((0, "0%"), (1, "<1%"), (982, "<1%"), (5000, "<1%"),
                               (9999, "<1%"), (10000, "1%"), (10001, "1%"), (67100, "7%")):
                with self.subTest(mist=mist, used=used):
                    info = self.facts.Facts(model="vendor/local", used=used, limit=1000000)
                    card = self.view.render("结果", info=info, single_line=True, mist=mist)
                    content = json.loads(card)["body"]["elements"][-1]["content"]
                    self.assertEqual(content.split("\u00a0")[-1], want)
                    self.assertTrue(content.startswith("local\u3000ctx\u00a0"))

    def test_footer_breaks_only_between_groups_without_a_dangling_dot(self):
        for model in ("", "local"):
            for used in (None, 982):
                info = self.facts.Facts(model=model, input_tokens=1698, output_tokens=884,
                                        used=used, limit=1000000)
                card = self.view.render("结果", info=info, mist=True)
                content = json.loads(card)["body"]["elements"][-1]["content"]
                groups = ([model] if model else []) + ["↑1.7k\u00a0·\u00a0↓884"]
                if used:
                    groups.append("ctx\u00a0982/1m\u00a0<1%")
                self.assertEqual(content.split("\u3000"), groups)

    def test_mist_footer_without_duplicate_time_or_status(self):
        info = self.facts.Facts(model="pool/deepseek-v4.1-flash", provider="custom",
                                input_tokens=6900, output_tokens=30, used=6900, limit=1000000)
        raw = self.view.render("核对完成", seconds=3, info=info, single_line=True, mist=True)
        status, answer, footer = json.loads(raw)["body"]["elements"]
        self.assertIn("已完成", status["columns"][0]["elements"][0]["content"])
        self.assertIn("3s", status["columns"][1]["elements"][0]["content"])
        self.assertEqual(footer["content"], '<font color="indigo">deepseek-v4.1-flash</font>'
                                           '\u3000↑6.9k\u00a0·\u00a0↓30\u3000ctx\u00a06.9k/1m\u00a0<1%')
        self.assertEqual(raw.count("3s"), 1)
        self.assertNotIn("custom", raw)
        self.assertNotIn("pool/", raw)

    def test_single_line_readback_preserves_status_tool_detail_and_footer(self):
        from copy import deepcopy
        from lab.readback import same_activity

        info = self.facts.Facts((self.facts.Step("read_file", "success", 3),),
                                "demo", "custom", 120, 9, 120, 128000)
        sent = json.loads(self.view.render("内容", seconds=1, info=info, single_line=True))
        received = deepcopy(sent)
        status, answer, line, panel, usage = received["body"]["elements"]
        received["config"].pop("update_multi")
        self.assertTrue(same_activity(sent, received))
        for item, key in ((status["columns"][0]["elements"][0]["icon"], "token"),
                          (status["columns"][1]["elements"][0], "content"),
                          (panel["elements"][-1], "content"), (panel["header"]["title"], "content"),
                          (answer, "content"), (line, "tag"), (usage, "content")):
            old, item[key] = item[key], "changed"
            self.assertFalse(same_activity(sent, received))
            item[key] = old
        mist = json.loads(self.view.render("内容", seconds=1, info=info, single_line=True, mist=True))
        self.assertTrue(same_activity(mist, deepcopy(mist)))
        self.assertFalse(same_activity(sent, mist))
        mismatch = deepcopy(mist)
        mismatch["body"]["elements"][-1]["content"] += "0"
        self.assertFalse(same_activity(mist, mismatch))
        self.assertFalse(same_activity(sent, json.loads(self.view.render("内容", seconds=1, info=info))))

    def test_single_line_live_panel_and_empty_answer(self):
        info = self.facts.Facts(thinking="可见示例")
        raw = self.view.render("", phase="stream", info=info, single_line=True)
        self.assertIn("思考中", raw)
        self.assertIn("实时思考", raw)
        self.assertNotIn("· running", raw)
        self.assertNotIn("0 次工具", raw)
        self.assertNotIn("footer", raw)
        self.assertIsNone(self.view.render("", info=info, single_line=True))
        completed = self.view.render("结果", info=info, single_line=True)
        self.assertNotIn("可见示例", completed)
        self.assertNotIn("collapsible_panel", completed)

    def test_single_line_cardkit_ids_include_thinking_and_folded_history(self):
        def identifiers(node):
            if isinstance(node, list):
                for child in node:
                    yield from identifiers(child)
            elif isinstance(node, dict):
                if "element_id" in node:
                    yield node["element_id"]
                for child in node.values():
                    yield from identifiers(child)

        many = (self.facts.Step("read_file", "success", 34),) * 128
        for phase, info in (("stream", self.facts.Facts(thinking="核对中")),
                            ("stream", self.facts.Facts(many[:2], thinking="核对中")),
                            ("final", self.facts.Facts(many, used=3015, limit=1000000))):
            body = self.view.render("核对", phase=phase, info=info, seconds=2, single_line=True)
            ids = list(identifiers(json.loads(body)))
            self.assertEqual(len(ids), len(set(ids)))
            for key in ids:
                self.assertRegex(key, r"^[A-Za-z][A-Za-z0-9_]{0,19}$")
            if phase == "final":
                self.assertIn("已折叠", body)
                self.assertIn("128 次工具调用", body)

    def test_single_line_keeps_complete_body_tables_and_overflow_policy(self):
        for text in ("正文" * 3200 + "。", "| 名称 | 数量 |\n|---|---|\n| A | 4 |", "输入\n\n```python\nprint(1)\n```"):
            base = json.loads(self.view.render(text))["body"]["elements"]
            actual = json.loads(self.view.render(text, single_line=True))["body"]["elements"]
            self.assertEqual(actual[1:], base)
        self.assertIsNone(self.view.render("大" * 28000, single_line=True))

    def test_body_matches_v5_task_layout(self):
        preset = importlib.import_module("hfc-feishu.display.config_rules").expand_reading_preset(
            {"reading_preset": "task", "timeline_expanded": False})
        options = importlib.import_module("hfc-feishu.display.render_options").card_render_options(preset)
        fields = ["duration", "model", "input_tokens", "output_tokens", "context", "subscription_usage"]
        samples = {
            "short": "好的。",
            "list": "**审批验证**\n\n只在隔离目录写入临时标记。\n\n- 允许一次，写入一份标记。\n- 拒绝，保留目录原状。",
            "table": "保留\n\n| 项目 | 数量 |\n|---|---|\n| 写入 | 1 |",
            "long": "正文" * 3200 + "。",
            "code": "请检查以下代码。\n\n```python\nprint(1)\n```",
        }
        now = 1_773_440_000
        for phase, state in (("stream", "streaming"), ("final", "completed")):
            for elapsed in (0, 12, 88, 3951):
                for name, text in samples.items():
                    with self.subTest(phase=phase, elapsed=elapsed, sample=name), patch("time.time", return_value=now):
                        snapshot = self.session.CardSession(
                            "", "", "", answer_text=text, created_at=now - elapsed,
                            updated_at=now, duration=elapsed, status=state)
                        expected = self.v5.render_card_result(
                            snapshot, title="Hermes Agent", mentions_enabled=False, footer_fields=fields, **options).card
                        if name == "list" and phase == "final":
                            summary = expected["config"]["summary"]
                            summary["content"] = summary["content"].replace("**", "")
                        actual = json.loads(self.view.render(text, phase=phase, seconds=elapsed))
                        self.assertEqual(actual, expected)

    def test_file_preview_and_request_audience_survive_receipt(self):
        prompt, stock = stock_prompt(kind="file_write", command="write_file hello\n+hello", description="review")
        card, review = self.view.approval_view(prompt, stock, 13, audience="Allowed reviewer")
        for item in (card, self.view.receipt_card(review, "approve_once"), self.view.receipt_card(review, "deny")):
            body = json.dumps(item, ensure_ascii=False)
            self.assertIn("文件写入预览", body)
            self.assertIn("Allowed reviewer", body)
            self.assertIn("hello", body)
            self.assertNotIn("完整命令", body)
        for kind in ("schedule", "unexpected"):
            prompt.kind = kind
            self.assertIsNone(self.view.approval_view(prompt, stock, 13))

    def test_prompt_and_both_receipts_match_v5_task_layout(self):
        prompt, stock = stock_prompt()
        deadline = "如果你在 5 分钟 内未回应，它将不会运行。"
        pending, review = self.view.approval_view(prompt, stock, 13, deadline=deadline)
        scope = "**操作说明**\n检查工作树\n\n**完整命令**\n" + r"python \-m pytest tests"
        for action, choice, label in (("", "", ""), ("approve_once", "once", "允许一次"), ("deny", "deny", "拒绝")):
            with self.subTest(action=action or "pending"):
                snapshot = self.session.CardSession("", "", "")
                snapshot.active_interaction = self.session.InteractionState(
                    interaction_id="", kind="approval", prompt="需要授权后继续执行",
                    description=scope if action else scope + "\n\n" + deadline,
                    options=[self.session.InteractionOption("允许一次", "once", "primary"),
                             self.session.InteractionOption("拒绝", "deny", "danger")],
                    status="completed" if action else "pending", choice=choice, choice_label=label)
                expected = self.v5.render_legacy_interaction_callback_card(
                    snapshot, title="Hermes Agent", presentation="task", mentions_enabled=False)
                # Only callback routing differs. Check the entire official value,
                # including the original request id, and all visible properties.
                if not action:
                    for button, original in zip(all_buttons(expected), all_buttons(stock), strict=True):
                        button["value"] = original["value"]
                actual = self.view.receipt_card(review, action) if action else pending
                self.assertEqual(actual, expected)

    def test_body_and_states(self):
        render = self.view.render
        for phase, label, color in (("stream", "执行中", "blue"), ("final", "已完成", "green")):
            raw = render("确认两条消息来自同一话题。", phase=phase, seconds=83)
            card = json.loads(raw)
            self.assertEqual(card["header"], {"template": color, "title": {
                "tag": "plain_text", "content": "Hermes Agent · " + label}})
            self.assertEqual(card["schema"], "2.0")
            self.assertTrue(card["config"]["update_multi"])
            elements = card["body"]["elements"]
            self.assertEqual(elements[0]["content"], "确认两条消息来自同一话题。")
            self.assertEqual(elements[0]["text_size"], "normal")
            self.assertEqual(elements[-1]["element_id"], "footer")
            self.assertEqual(elements[-1]["text_size"], "notation")
            self.assertIn("1m23s", elements[-1]["content"])
            self.assertNotIn("Unknown", raw)
            self.assertEqual(self.limit.serialize_card_for_delivery(card), raw)

    def test_final_and_prelude_are_different_and_stable(self):
        raw = self.view.render("确认范围")
        self.assertNotIn("footer", raw)
        self.assertNotIn("0s", raw)
        self.assertEqual(raw, self.view.render("确认范围"))
        before = self.view.render("确认范围", phase="preface")
        self.assertIn("状态更新", before)
        self.assertNotIn("已完成", before)
        self.assertNotIn("等待审批", before)
        self.assertNotIn("button", before)

    def test_topic_summary_is_plain_while_the_card_keeps_markdown(self):
        text = "**审批结果**\n\n共 **1 次**。保留 2 ** 3 和 a_b。"
        for phase in ("preface", "final"):
            new = json.loads(self.view.render(text, phase=phase, seconds=35))
            self.assertEqual(new["config"]["summary"]["content"], "审批结果 共 1 次。保留 2 ** 3 和 a_b。")
            self.assertEqual(new["body"]["elements"][0]["content"], text)
            old = json.loads(self.view.render(text, phase=phase, seconds=35, original_summary=True))
            self.assertIn("**审批结果**", old["config"]["summary"]["content"])
            old["config"]["summary"] = new["config"]["summary"]
            self.assertEqual(old, new)
        stream = json.loads(self.view.render(text, phase="stream"))
        self.assertEqual(stream["config"]["summary"]["content"], "生成中")
        large = json.loads(self.view.render("**" + "长" * 180 + "**"))
        self.assertEqual(large["config"]["summary"]["content"], "长" * 119 + "…")

    def test_full_content_and_budget(self):
        self.assertIsNone(self.view.render(""))
        self.assertIsNone(self.view.render("内容" * 5100))
        self.assertIsNone(self.view.render("x" * 28000))
        text = "正文" * 3200 + "。"
        elements = json.loads(self.view.render(text))["body"]["elements"]
        self.assertEqual("".join(x["content"] for x in elements if x.get("element_id", "").startswith("main_content")), text)

    def test_scoped_native_actions_and_receipt(self):
        for choices in (("once", "deny"), ("once", "session", "always", "deny"), ("deny",)):
            prompt, stock = stock_prompt(choices)
            view = self.view.approval_view(prompt, stock, 13, deadline="5 分钟后失效")
            self.assertIsNotNone(view)
            card, review = view
            raw = self.limit.serialize_card_for_delivery(card)
            self.assertNotIn("schema", card)
            self.assertEqual(card["header"]["title"]["content"], "Hermes Agent · 等待审批")
            self.assertEqual(card["header"]["template"], "orange")
            self.assertTrue(card["config"]["update_multi"])
            self.assertIn("操作说明", raw)
            self.assertIn("完整命令", raw)
            self.assertIn("5 分钟后失效", raw)
            self.assertIn("column_set", raw)
            self.assertNotIn("hfc_action", raw)
            self.assertNotIn("callback_token", raw)
            self.assertEqual([b["value"] for b in all_buttons(card)], [b["value"] for b in all_buttons(stock)])
            for action, label in zip(("approve_once", "deny"), ("允许一次", "拒绝"), strict=True):
                if action == "approve_once" and "once" not in choices:
                    continue
                receipt = self.view.receipt_card(review, action)
                self.assertFalse(list(all_buttons(receipt)))
                static = self.limit.serialize_card_for_delivery(receipt)
                self.assertIn("选择已记录", static)
                self.assertIn("已选择：" + label, static)
                self.assertIn("操作说明", static)
                for fragment in ("5 分钟后失效", "approval_id", "hermes_action", "interaction_id", "hfc_action"):
                    self.assertNotIn(fragment, static)

    def test_no_template_on_an_unknown_action_or_a_mismatched_id(self):
        prompt, card = stock_prompt()
        self.assertIsNone(self.view.approval_view(prompt, card, 17))
        self.assertIsNone(self.view.approval_view(None, card, 13))
        card["elements"][1]["actions"][0]["value"]["hermes_action"] = "approve_always"
        self.assertIsNone(self.view.approval_view(prompt, card, 13))
        prompt, card = stock_prompt(("once", "once", "deny"))
        self.assertIsNone(self.view.approval_view(prompt, card, 13))

    def test_only_the_exact_hermes_file_guard_notice_is_localized(self):
        name = "示例文件.md"
        reason = (f"Write to protected agent-instruction file(s): {name}. "
                  "These files steer future agent behavior; approval is always "
                  "required (not bypassed by auto-approve).")
        command = f"<write to {name}>"
        prompt, card = stock_prompt(command=command, description=reason)
        pending, review = self.view.approval_view(prompt, card, 13)
        for output in (pending, self.view.receipt_card(review, "deny")):
            body = "\n".join(e.get("content", "") for e in output["elements"])
            self.assertIn("受保护的指令文件", body)
            self.assertIn("自动批准", body)
            self.assertIn("每次写入", body)
            self.assertIn(r"&lt;write to 示例文件\.md&gt;", body)
        for op, note in ((command, reason + " Check flags."), ("another operation", reason)):
            prompt, card = stock_prompt(command=op, description=note)
            _, review = self.view.approval_view(prompt, card, 13)
            self.assertIn("Write to protected", review.description)
            self.assertIn("Check flags" if op == command else op, review.description)

    def test_extra_payload_and_untyped_button_ids_are_not_reinterpreted(self):
        for value in (13.0, "13", None):
            prompt, card = stock_prompt()
            card["elements"][1]["actions"][0]["value"]["approval_id"] = value
            self.assertIsNone(self.view.approval_view(prompt, card, 13))
        prompt, card = stock_prompt()
        card["elements"][1]["actions"].append({"tag": "select_static"})
        self.assertIsNone(self.view.approval_view(prompt, card, 13))

    def test_scope_preserved_no_markdown_injection_no_hidden_grants(self):
        prompt, card = stock_prompt(command="echo [查看](example) <at id=all> **abc**", smart_denied=True)
        view, review = self.view.approval_view(prompt, card, 13, warning="仅限一次")
        visible = "\n".join(e.get("content", "") for e in view["elements"])
        self.assertIn("仅限一次", visible)
        self.assertIn(r"\[查看\]", visible)
        self.assertNotIn("<at id=all>", visible)
        self.assertNotIn("始终允许", visible)
        self.assertNotIn("本会话允许", visible)
        self.assertIn("仅限一次", str(self.view.receipt_card(review, "deny")))

    def test_mask_secrets_on_the_prompt_and_the_permanent_receipt(self):
        prompt, stock = stock_prompt(command="TOKEN=fixturevalue tool --check", description="Bearer fakevalue123")
        card, review = self.view.approval_view(prompt, stock, 13)
        for item in (card, self.view.receipt_card(review, "approve_once")):
            text = self.limit.serialize_card_for_delivery(item)
            self.assertNotIn("fixturevalue", text)
            self.assertNotIn("fakevalue123", text)
            self.assertIn("REDACTED", text)
            self.assertIn("check", text)

    def test_missing_display_pin_cannot_silently_substitute_the_checkout(self):
        with patch.object(build, "DISPLAY_PIN", "0" * 64):
            with self.assertRaisesRegex(ValueError, "unmodified V5"):
                build.display_files()

    def test_out_of_budget_or_incomplete_scope_retains_the_official_path(self):
        for text in ("", "操作" * 6400):
            prompt, card = stock_prompt(command=text)
            self.assertIsNone(self.view.approval_view(prompt, card, 13))

    def test_no_legacy_runtime_is_in_the_bundle(self):
        display = self.bundle / "display"
        self.assertTrue((display / "render.py").is_file())
        self.assertFalse(any((display / x).exists() for x in (
            "hook_runtime.py", "server.py", "hermes_plugin_runtime.py", "install", "interaction_resolver.py")))
