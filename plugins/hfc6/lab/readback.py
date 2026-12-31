"""Read-only comparison for the lab's final answer + tools + usage card.

Feishu's user_card_content expands platform defaults, drops some style fields
and splits a coloured tool row around bold Markdown. Compare the visible data
and element order. This does not attempt to prove client typography or layout.
"""
from copy import deepcopy
import re


_TOOL = re.compile(r"""<font color=(["'])([a-z]+)\1>([^<>]*)</font>""")
_ORDERED = re.compile(r"[0-9]{1,9}\. \S")


def _tool_text(content):
    # Accept only a sequence of adjacent, identically coloured runs. Do not
    # strip arbitrary markup, whitespace, links, numbers or Markdown.
    offset, color, parts = 0, None, []
    for match in _TOOL.finditer(content):
        if match.start() != offset or color not in (None, match[2]):
            raise ValueError("different tool formatting")
        color, offset = match[2], match.end()
        parts.append(match[3])
    if not parts or offset != len(content):
        raise ValueError("unrecognized tool formatting")
    return color, "".join(parts)


def _row(element, *, tool=False):
    if element["tag"] != "markdown" or not isinstance(element["content"], str):
        raise ValueError("unexpected row")
    content = element["content"]
    return element["element_id"], _tool_text(content) if tool else content


def _columns(row):
    if row["tag"] != "column_set" or not 1 <= len(row["columns"]) <= 2:
        raise ValueError("expected single-line status or metrics")
    items = []
    for column in row["columns"]:
        if column["tag"] != "column":
            raise ValueError("expected column")
        [item] = column["elements"]
        badge = item.get("element_id") == "turn_state" and item.get("content", "").startswith("<text_tag ")
        items.append((_row(item, tool=not badge), item.get("icon")))
    return row["element_id"], tuple(items)


def _list_spacing(text):
    # IM drops a blank line around a top-level hyphen list, or after
    # a numbered list. Keep paragraph breaks, item gaps and code intact.
    if "```" in text or "~~~" in text:
        return text
    lines = text.split("\n")
    result = []
    for i, line in enumerate(lines):
        if not line and 0 < i < len(lines) - 1:
            left, right = lines[i - 1], lines[i + 1]
            if left and right and not left[0].isspace() and not right[0].isspace():
                if _ORDERED.match(left):
                    if not _ORDERED.match(right) and not right.startswith("- "):
                        continue
                elif not _ORDERED.match(right) and left.startswith("- ") != right.startswith("- "):
                    continue
        result.append(line)
    return "\n".join(result)


def _mist_readback(sent, received):
    # Only undo changes seen on the IM read side. Keep the original objects
    # intact and leave the ordinary comparison in charge of every other field.
    _, body, panel, footer = sent["body"]["elements"]
    result = deepcopy(received)
    _, observed, timeline, usage = result["body"]["elements"]
    if panel.get("background_color") != "grey-50" or timeline.get("background_color") != "grey-50":
        return received
    if observed["content"] == _list_spacing(body["content"]):
        observed["content"] = body["content"]
    expected = panel["header"]["title"]
    title = timeline["header"]["title"]
    if "element_id" not in expected and re.fullmatch(r"_[0-9]+", title.get("element_id", "")):
        del title["element_id"]
    if expected.get("text_size") == "small":
        title.setdefault("text_size", "small")
    for source, target in ((expected, title), (footer, usage)):
        # Quotes around the colour attribute only, never text inside a run.
        if target["content"] == _TOOL.sub(r"<font color='\2'>\3</font>", source["content"]):
            target["content"] = source["content"]
    return result


def _activity(card):
    if "header" not in card:
        status, answer, *rules, panel, footer = card["body"]["elements"]
        if [rule["tag"] for rule in rules] != ([] if panel.get("background_color") == "grey-50" else ["hr"]):
            raise ValueError("unexpected timeline separator")
        if (card["schema"] != "2.0" or panel["tag"] != "collapsible_panel"
                or type(panel["expanded"]) is not bool or not panel["elements"]):
            raise ValueError("expected single-line activity layout")
        return ("single_line", card["config"]["summary"]["content"], _columns(status), _row(answer),
                panel["element_id"], panel["header"]["title"], panel["expanded"],
                tuple(_row(e, tool=e["element_id"] != "turn_details") for e in panel["elements"]),
                _columns(footer) if footer["tag"] == "column_set" else _row(footer))
    answer, panel, line, usage = card["body"]["elements"]
    if (card["schema"] != "2.0" or panel["tag"] != "collapsible_panel"
            or type(panel["expanded"]) is not bool or line["tag"] != "hr" or not panel["elements"]):
        raise ValueError("expected V5 activity layout")
    return (
        card["header"], card["config"]["summary"]["content"], _row(answer),
        panel["element_id"], panel["header"]["title"], panel["expanded"],
        tuple(_row(row, tool=True) for row in panel["elements"]), _row(usage),
    )


def same_activity(sent, received):
    try:
        original = _activity(sent)
        if original == _activity(received):
            return True
        return ("header" not in sent and "header" not in received
                and original == _activity(_mist_readback(sent, received)))
    except (KeyError, TypeError, ValueError, AttributeError):
        return False
