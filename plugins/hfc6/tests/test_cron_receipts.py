"""Cron receipt scope is one fire/target, not answer text or a scheduler worker."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
import sqlite3
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from plugin import cron_receipts as c


@unittest.skipUnless(os.name == "posix", "requires private POSIX receipt directory")
class CronReceiptTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.route = c.Route("private-fire", "private-profile", "oc_chat", "omt_topic",
                             "cli_bot", "feishu", "private report")

    def test_pending_and_confirmed_survive_new_connection(self):
        a = c.reserve(self.home, self.route)
        self.assertEqual(a.state, "fresh")
        self.assertEqual(c.reserve(self.home, self.route), c.Decision("pending", a.nonce))
        self.assertFalse(c.confirm(self.home, self.route, "wrong", "om_id"))
        self.assertTrue(c.confirm(self.home, self.route, a.nonce, "om_id"))
        self.assertEqual(c.lookup(self.home, self.route), c.Decision("confirmed", a.nonce, "om_id"))
        self.assertFalse(c.confirm(self.home, self.route, a.nonce, "om_other"))
        self.assertFalse(c.discard_proven_rejected(self.home, self.route, a.nonce))

    def test_same_body_new_fire_or_target(self):
        a = c.reserve(self.home, self.route)
        for route in (replace(self.route, execution="fire2"), replace(self.route, thread="other"),
                      replace(self.route, chat="oc_other"), replace(self.route, profile="beta")):
            b = c.reserve(self.home, route)
            self.assertEqual(b.state, "fresh")
            self.assertNotEqual(a.nonce, b.nonce)

    def test_same_fire_target_conflict(self):
        c.reserve(self.home, self.route)
        for route in (replace(self.route, content="different"), replace(self.route, app="cli_other"),
                      replace(self.route, domain="lark")):
            self.assertEqual(c.reserve(self.home, route).state, "conflict")
            self.assertEqual(c.lookup(self.home, route).state, "conflict")

    def test_concurrent_single_reservation(self):
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda _: c.reserve(self.home, self.route), range(12)))
        self.assertEqual([r.state for r in results].count("fresh"), 1)
        self.assertTrue(all(r.state in ("fresh", "pending") for r in results))
        self.assertEqual(len({r.nonce for r in results}), 1)

    def test_proven_rejection_and_capacity(self):
        a = c.reserve(self.home, self.route)
        self.assertFalse(c.discard_proven_rejected(self.home, self.route, "wrong"))
        self.assertTrue(c.discard_proven_rejected(self.home, self.route, a.nonce))
        self.assertEqual(c.lookup(self.home, self.route).state, "absent")
        with patch.object(c, "LIMIT", 1):
            self.assertEqual(c.reserve(self.home, self.route).state, "fresh")
            self.assertEqual(c.reserve(self.home, replace(self.route, execution="another")).state, "capacity")
            self.assertEqual(c.lookup(self.home, self.route).state, "pending")

    def test_unsafe_directory_and_db(self):
        folder = self.home / "hfc6-display"
        folder.mkdir(mode=0o755)
        self.assertEqual(c.lookup(self.home, self.route).state, "absent")
        self.assertEqual(c.reserve(self.home, self.route).state, "unavailable")
        folder.chmod(0o700)
        target = self.home / "elsewhere"
        target.write_text("do not modify")
        (folder / "cron-receipts.sqlite").symlink_to(target)
        self.assertEqual(c.reserve(self.home, self.route).state, "unavailable")
        self.assertEqual(c.lookup(self.home, self.route).state, "unavailable")
        self.assertEqual(target.read_text(), "do not modify")

    def test_unreadable_or_malformed_existing_receipt_is_not_absent(self):
        c.reserve(self.home, self.route)
        with patch.object(c, "_db", side_effect=FileNotFoundError):
            self.assertEqual(c.lookup(self.home, self.route).state, "unavailable")
        path = self.home / "hfc6-display" / "cron-receipts.sqlite"
        with sqlite3.connect(path) as db:
            db.execute("UPDATE cron_receipts SET message_id = 'not-a-feishu-message'")
        self.assertEqual(c.lookup(self.home, self.route).state, "unavailable")
        self.assertEqual(c.reserve(self.home, self.route).state, "unavailable")

    def test_only_hashes_stored(self):
        c.reserve(self.home, self.route)
        data = (self.home / "hfc6-display" / "cron-receipts.sqlite").read_bytes()
        for raw in ("private-fire", "private-profile", "oc_chat", "omt_topic", "cli_bot", "private report"):
            self.assertNotIn(raw.encode(), data)
