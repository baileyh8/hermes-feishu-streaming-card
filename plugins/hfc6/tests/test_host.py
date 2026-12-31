"""Compatibility properties that do not need a Hermes installation."""
import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from plugin.delivery import Owner
from plugin.host import FinalDelivery, approval_ids, awaiting_input


class IdentityTests(unittest.IsolatedAsyncioTestCase):
    async def test_copied_context_is_not_a_permit(self):
        owner = Owner("app", "profile", "chat", "thread", "sender", "session", "om_id", "om_root")
        event = object()
        route = {"thread_id": "thread"}
        scope = FinalDelivery.open(owner, ("om_id", "om_root"), "text", event)

        async def child(content="text", metadata=route):
            return scope.matches("chat", content, metadata)

        def bind(ev=event, oid="id"):
            scope.bind(ev, "session", "text", route, oid, lambda *a: "id")

        bind(object())
        bind(oid="other")
        self.assertFalse(await asyncio.create_task(child()))
        bind()
        self.assertTrue(await asyncio.create_task(child()))
        self.assertFalse(await asyncio.create_task(child(metadata=dict(route))))
        self.assertFalse(await asyncio.create_task(child(content="different")))
        self.assertFalse(scope.matches("other", "text", route))
        scope.close()
        bind()
        self.assertFalse(await asyncio.create_task(child()))
        self.assertFalse(scope.matches("chat", "text", route))
        self.assertTrue(scope.expired_send("chat", "text", route))
        self.assertFalse(scope.expired_send("chat", "text", dict(route)))
        self.assertIsNone(scope.event)
        self.assertFalse(scope.oid)

    def test_unknown_queue_is_not_an_empty_queue(self):
        gate = SimpleNamespace()
        api = SimpleNamespace()
        with patch.dict("sys.modules", {"approval.gate": gate, "approval.clarify_gateway": api}):
            self.assertIsNone(approval_ids("s"))
            self.assertIsNone(awaiting_input("s"))
            for invalid in (None, "pending", [{}], [{"request_id": 123}]):
                gate.list_gateway_approval_authority = lambda s, value=invalid: value
                self.assertIsNone(approval_ids("s"))
            gate.list_gateway_approval_authority = lambda s: []
            self.assertEqual(approval_ids("s"), frozenset())
            api.has_pending = lambda s: 0
            self.assertIsNone(awaiting_input("s"))
