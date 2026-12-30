"""Sanitized reproduction of Feishu user_card_content for a completed activity card."""
from copy import deepcopy
import unittest

from lab.readback import same_activity


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        def line(index):
            return {"tag": "markdown", "element_id": f"tool_{index}",
                    "content": f'<font color="green">✓ **read_file** · #{index} · 34ms</font>'}

        panel = {"tag": "collapsible_panel", "expanded": False, "element_id": "log",
                 "header": {"title": {"tag": "plain_text", "content": "执行过程"}},
                 "elements": [line(2), line(1)]}
        self.sent = {
            "schema": "2.0", "config": {"summary": {"content": "实收 32 箱"}, "update_multi": True},
            "header": {"template": "green", "title": {"tag": "plain_text", "content": "已完成"}},
            "body": {"elements": [
                {"tag": "markdown", "content": "实收 32 箱", "element_id": "answer"}, panel, {"tag": "hr"},
                {"tag": "markdown", "content": "6s · ↑5.7k · ↓245", "element_id": "usage"}]}}
        self.got = deepcopy(self.sent)
        self.got["config"].pop("update_multi")
        self.elements = self.got["body"]["elements"]
        self.panel = self.elements[1]
        self.panel["header"] = self.panel.pop("header")  # different key order in IM GET
        self.panel["header"]["icon_position"] = "right"
        self.rows = self.panel["elements"]
        for index, row in zip((2, 1), self.rows, strict=True):
            row["content"] = ("<font color='green'>✓ </font><font color='green'>**read_file**</font>"
                              f"<font color='green'> · #{index} · 34ms</font>")

    def test_platform_font_split_is_the_same_display(self):
        self.assertTrue(same_activity(self.sent, self.got))
        self.assertTrue(same_activity(self.sent, self.sent))

    @staticmethod
    def mist(card, *, readback):
        card.pop("header")
        answer, panel, _, footer = card["body"]["elements"]
        answer["content"] = "**盘点结果**\n\n- 甲 3\n- 乙 2\n\n合计 5\n\n检查结束"
        panel["background_color"] = "grey-50"
        title = {"tag": "markdown", "content": '**执行过程**　<font color="grey">2 次工具调用</font>'}
        panel["header"]["title"] = title
        footer["content"] = '<font color="indigo">model</font> · ↑120 · ↓9 · ctx\u00a0120/128k\u00a00%'
        if readback:
            title["element_id"] = "_4"
            answer["content"] = answer["content"].replace("\n\n", "\n", 2)
            for item in (title, footer):
                item["content"] = item["content"].replace('"', "'")
        else:
            title["text_size"] = "small"
        state = {"tag": "markdown", "element_id": "turn_state",
                 "content": "<text_tag color='green'>已完成</text_tag>"}
        status = {"tag": "column_set", "element_id": "turn_status",
                  "columns": [{"tag": "column", "elements": [state]}]}
        card["body"]["elements"] = [status, answer, panel, footer]
        return state, answer, title, footer

    def test_mist_generated_title_id_font_quotes_and_list_spacing(self):
        self.mist(self.sent, readback=False)
        state, answer, title, footer = self.mist(self.got, readback=True)
        original = deepcopy(self.got)
        self.assertTrue(same_activity(self.sent, self.got))
        self.assertEqual(self.got, original)
        for item, old, new in (
            (state, "已完成", "执行中"), (title, "执行过程", "其他"),
            (title, "2 次", "3 次"), (title, "grey", "red"),
            (answer, "甲 3", "甲 4"), (answer, "\n- 乙", "\n\n- 乙"),
            (answer, "\n\n检查", "\n检查"), (self.rows[0], "✓", "✗"),
            (footer, "indigo", "blue"), (footer, "120", "121"), (footer, "0%", "1%"),
        ):
            with self.subTest(change=old):
                before = item["content"]
                item["content"] = before.replace(old, new)
                self.assertFalse(same_activity(self.sent, self.got))
                item["content"] = before
        title["element_id"] = "unrelated"
        self.assertFalse(same_activity(self.sent, self.got))

    def test_mist_ordered_list_trailing_boundary_only(self):
        _, sent, _, _ = self.mist(self.sent, readback=False)
        _, got, _, _ = self.mist(self.got, readback=True)
        sent["content"] = "装车方案\n1. 甲\n2. 乙\n\n核对完毕\n\n备注"
        observed = sent["content"].replace("\n\n核对", "\n核对")
        got["content"] = observed
        self.assertTrue(same_activity(self.sent, self.got))
        for before, after in (("2. ", "3. "), ("乙", "丙"), ("\n\n备注", "\n备注")):
            got["content"] = observed.replace(before, after)
            self.assertFalse(same_activity(self.sent, self.got))
        for text in ("1. 甲\n\n2. 乙", "    1. 甲\n\n小结", "1. 甲\n\n  嵌套",
                     "1. 甲\n\n- 乙", "1. 甲\n\n\n小结", "```\n1. 甲\n\n小结\n```"):
            with self.subTest(text=text):
                sent["content"] = text
                got["content"] = text.replace("\n\n", "\n", 1)
                self.assertFalse(same_activity(self.sent, self.got))

    def test_tool_color_duration_and_order_are_not_ignored(self):
        original = self.rows[0]["content"]
        for changed in ("red", ""):
            self.rows[0]["content"] = original.replace("green", changed, 1)
            self.assertFalse(same_activity(self.sent, self.got))
        for value in (original.replace("34ms", "39ms"), original + " extra", original.replace("**", "")):
            self.rows[0]["content"] = value
            self.assertFalse(same_activity(self.sent, self.got))
        self.rows[0]["content"] = original
        self.rows.reverse()
        self.assertFalse(same_activity(self.sent, self.got))

    def test_answer_usage_summary_and_panel_are_checked(self):
        for node, key, new in (
            (self.got["header"], "template", "red"),
            (self.got["config"]["summary"], "content", "实收 33 箱"),
            (self.elements[0], "content", "实收 33 箱"),
            (self.elements[-1], "content", "6s · ↑5.7k · ↓246"),
            (self.panel, "expanded", True),
            (self.panel["header"]["title"], "content", "其他"),
            (self.rows[0], "element_id", "other"),
            (self.rows[1], "tag", "button"),
        ):
            old, node[key] = node[key], new
            self.assertFalse(same_activity(self.sent, self.got), key)
            node[key] = old
        self.elements.pop()
        self.assertFalse(same_activity(self.sent, self.got))
        self.assertFalse(same_activity({}, {}))
