"""Probe actual call shapes without invoking a registration or a delivery."""
from types import SimpleNamespace
import unittest

from plugin.capabilities import accepts, check_adapter, verified_audience, require


class Compatible:
    async def send_final_ledgered(self, event, key, body, md, *, reply_to,
                                  is_ephemeral_response=False, future_option=None):
        raise AssertionError("a probe must have no side effects")

    async def _record_delivery_obligation(self, *args, **kw):
        raise AssertionError

    def _send_retry_is_final(self, result):
        raise AssertionError

    def pause_typing_for_chat(self, chat):
        raise AssertionError


class CapabilityTests(unittest.TestCase):
    def test_extensions_and_wrappers_do_not_require_a_version_allowlist(self):
        check_adapter(Compatible)
        require("register_platform", lambda **fields: None, name="feishu")
        self.assertTrue(accepts(lambda a, b, *, sdk_phase=None: None, "hook", object()))
        self.assertFalse(accepts(None, "hook", object()))

    def test_incompatible_delivery_refused_before_registration(self):
        for name, value in [("send_final_ledgered", None),
                            ("_record_delivery_obligation", lambda self, event: None),
                            ("_send_retry_is_final", lambda self, result, new_required: None)]:
            with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, name):
                check_adapter(type("Drift", (Compatible,), {name: value}))

    def test_only_reproduce_approval_body_with_verified_audience_and_type(self):
        prompt = SimpleNamespace(command="echo hi", description="why", smart_denied=False, text="ordinary",
                                 session_key="session", request_id="request")
        def render(*args, audience=""):
            return "ordinary" + audience, False
        def lookup(session, request):
            self.assertEqual((session, request), ("session", "request"))
            return "requester"
        self.assertEqual(verified_audience(prompt, None, render, None), "")
        self.assertIsNone(verified_audience(prompt, None, render, lookup))
        prompt.text += "requester"
        self.assertIsNone(verified_audience(prompt, None, render, None))
        for kind in ("command", "file_write"):
            prompt.kind = kind
            self.assertEqual(verified_audience(prompt, None, render, lookup), "requester")
        prompt.audience = "unverified"
        self.assertIsNone(verified_audience(prompt, None, render, lookup))
        prompt.audience = ""
        self.assertIsNone(verified_audience(prompt, None, None, lookup))
        self.assertIsNone(verified_audience(prompt, None, lambda *a, **kw: (prompt.text, True), lookup))
        for kind in ("schedule", "schedule_batch", "future"):
            prompt.kind = kind
            self.assertIsNone(verified_audience(prompt, None, render, lookup))
