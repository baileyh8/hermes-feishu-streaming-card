"""Run offline. No Hermes import, network, credentials or user profile."""
import asyncio
import unittest

from plugin.delivery import Book, Owner, Receipt


def owner(**changes):
    fields = dict(app="bot", profile="work", chat="chat", thread="shared",
                  actor="a", session="same", incoming="input-a")
    return Owner(**{**fields, **changes})


class DisplayClockTests(unittest.TestCase):
    def test_elapsed_freezes_for_retry_then_continues_for_approval(self):
        now = [10.0]
        book = Book(clock=lambda: now[0])
        slot = book.seed(owner(), "stream")
        now[0] = 13.9
        self.assertEqual(slot.elapsed(final=False), 3)
        now[0] = 16.5
        slot.preface = True
        slot.approval_placeholder = True
        self.assertEqual(slot.elapsed(final=True), 6)
        now[0] = 30.0
        self.assertEqual(slot.elapsed(final=True), 6)
        slot.closed = True
        slot.boundary = "approval"
        self.assertTrue(slot.advance("approval"))
        self.assertFalse(slot.preface)
        self.assertFalse(slot.approval_placeholder)
        self.assertEqual(slot.elapsed(final=True), 20)


class Wire:
    def __init__(self):
        self.calls = []
        self.drop = 0
        self.reject = False

    async def write(self, route, payload, target, nonce):
        await asyncio.sleep(0)
        self.calls.append((route, payload, target, nonce))
        if self.reject:
            return Receipt("rejected")
        if self.drop:
            self.drop -= 1
            raise TimeoutError
        return Receipt("confirmed", target or "out-" + nonce)


class DeliveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.book = Book()
        self.wire = Wire()
        self.route = owner()
        self.item = self.book.seed(self.route, "s")

    async def post(self, body, final=False):
        return await self.item.publish(body, final, self.wire.write)

    async def test_duplicate_late_and_conflicting_final(self):
        await self.post("old")
        r1, r2 = await asyncio.gather(self.post("new", True), self.post("new", True))
        self.assertEqual(r1, r2)
        self.assertEqual(r1.state, "confirmed")
        self.assertEqual((await self.post("old")).state, "conflict")
        self.assertEqual((await self.post("changed", True)).state, "conflict")
        self.assertEqual(len(self.wire.calls), 2)
        self.assertEqual(self.wire.calls[1][2], r1.message_id)

    async def test_same_snapshot_closes_without_second_write(self):
        first = await self.post("body")
        self.assertEqual(first, await self.post("body", True))
        self.assertTrue(self.item.closed)
        self.assertEqual(len(self.wire.calls), 1)

    async def test_two_senders_one_topic_and_all_identity_dimensions(self):
        other = owner(actor="b", incoming="input-b")
        second = self.book.seed(other, "t")
        await asyncio.gather(self.post("same", True), second.publish("same", True, self.wire.write))
        self.assertNotEqual(self.item.message_id, second.message_id)
        for k in vars(self.route):
            changed = owner(**{k: "other"})
            self.assertIsNone(self.book.lookup(changed, "s"))
            self.assertIsNone(self.book.seed(changed, "s"))
        self.assertIsNone(self.book.seed(self.route, "another"))

    async def test_new_segment_requires_boundary_even_for_same_text(self):
        first = await self.post("same", True)
        self.assertIsNone(self.book.seed(self.route, "s"))
        self.item.boundary = "clarify"
        self.assertIs(self.book.seed(self.route, "s"), self.item)
        self.assertFalse(self.item.closed)
        second = await self.post("same", True)
        self.assertNotEqual(first.message_id, second.message_id)
        self.assertEqual(self.item.part, 1)

    async def test_lost_create_ack_locks_payload_and_uuid(self):
        self.wire.drop = 1
        self.assertEqual((await self.post("a")).state, "unknown")
        result = await self.post("b", True)
        self.assertEqual(result.state, "confirmed")
        a, retry, patch = self.wire.calls
        self.assertEqual(a, retry)
        self.assertEqual(patch[1:3], ("b", result.message_id))

    async def test_lost_patch_is_retried_on_original_message(self):
        first = await self.post("old")
        self.wire.drop = 1
        self.assertEqual((await self.post("new", True)).state, "unknown")
        self.assertFalse(self.item.closed)
        result = await self.post("new", True)
        self.assertEqual(result, first)
        self.assertEqual([r[2] for r in self.wire.calls], ["", first.message_id, first.message_id])

    async def test_failure_cannot_be_promoted_to_success(self):
        self.wire.reject = True
        self.assertEqual((await self.post("one", True)).state, "rejected")
        self.assertFalse(self.item.closed)
        self.assertFalse(self.item.message_id)
        self.assertTrue(self.item.native)

    async def test_reject_after_timeout_is_still_uncertain(self):
        self.wire.drop = 1
        await self.post("one", True)
        self.wire.reject = True
        self.assertEqual((await self.post("one", True)).state, "unknown")
        self.assertFalse(self.item.native)

    async def test_cancel_does_not_release_a_second_create(self):
        started = asyncio.Event()

        async def block(route, payload, target, nonce):
            self.wire.calls.append((route, payload, target, nonce))
            started.set()
            await asyncio.Event().wait()

        job = asyncio.create_task(self.item.publish("one", True, block))
        await started.wait()
        job.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await job
        await self.post("one", True)
        self.assertEqual(self.wire.calls[0], self.wire.calls[1])

    async def test_full_book_does_not_displace_live_or_pending_owner(self):
        now = [0]
        book = Book(limit=1, ttl=60, clock=lambda: now[0])
        first = book.seed(self.route, "one")
        self.assertIsNone(book.seed(owner(actor="other", incoming="in2"), "two"))
        async with first.lock:
            now[0] = 61
            self.assertIsNone(book.seed(owner(actor="other", incoming="in2"), "two"))
        self.assertIsNotNone(book.seed(owner(actor="other", incoming="in2"), "two"))
        self.assertIsNone(book.lookup(self.route, "one"))

    async def test_short_answer_flushes_only_the_final(self):
        write = self.wire.write
        for partial in ("a", "ab", "abc"):
            self.assertTrue(self.item.queue_preview(partial, write, 0))
        await self.post("abc", True)
        await asyncio.sleep(0.01)
        self.assertFalse(self.item.queue_preview("stale", write))
        self.assertEqual([c[1] for c in self.wire.calls], ["abc"])
        self.assertIsNone(self.item.timer)
        self.assertIsNone(self.item.sending)

    async def test_preview_coalesces_and_final_keeps_the_confirmed_target(self):
        ack = asyncio.Event()
        entered = asyncio.Event()

        async def waiting(route, payload, target, nonce):
            entered.set()
            await ack.wait()
            return await self.wire.write(route, payload, target, nonce)

        self.item.queue_preview("one", waiting, 0)
        self.item.queue_preview("two", waiting, 0)
        await asyncio.wait_for(entered.wait(), 1)
        self.item.queue_preview("replaceable", waiting, 0)
        final = asyncio.create_task(self.post("complete", True))
        await asyncio.sleep(0)
        self.assertFalse(final.done())
        ack.set()
        result = await asyncio.wait_for(final, 1)
        self.assertEqual([c[1:3] for c in self.wire.calls], [("two", ""), ("complete", result.message_id)])
        self.assertFalse(self.item.preview)
        self.assertIsNone(self.item.timer)

    async def test_lost_preview_ack_is_not_retried_for_every_frame(self):
        self.wire.drop = 1
        self.item.queue_preview("first", self.wire.write, 0)
        await asyncio.sleep(0.01)
        for i in range(100):
            self.assertTrue(self.item.queue_preview(str(i), self.wire.write, 0))
        await asyncio.sleep(0.01)
        self.assertEqual(len(self.wire.calls), 1)
        self.assertEqual((await self.post("last", True)).state, "confirmed")
        self.assertEqual(self.wire.calls[0], self.wire.calls[1])
        self.assertEqual(len(self.wire.calls), 3)
