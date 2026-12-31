"""Temporary display receipts never stand in for an active native claim."""
from contextlib import closing
from dataclasses import replace
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from plugin.delivery import Owner, digest
from plugin.facts import Facts, Step
from plugin.receipts import Write, lookup, remember, TTL


def compute(session, incoming, text):
    return digest("/".join([session, incoming, text])).hex()


@unittest.skipUnless(os.name == "posix", "requires private POSIX receipt directory")
class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = self.home / "state.db"
        self.cache = self.home / "hfc6-display" / "receipts.sqlite"
        self.route = Owner("app", "profile", "chat", "thread", "private-sender",
                           "private-key", "om_original", "om_root")
        self.oid = compute(self.route.session, self.route.incoming, "private-content")
        self.write = Write(self.route, "om_outgoing", str(uuid4()), digest("private-card"))
        self.args = dict(home=self.home, app="app", profile="profile", chat="chat", thread="thread",
                         content="private-content", payload="private-card", compute=compute,
                         started=lambda pid: 54321, matches=lambda a, b: a == b)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("""CREATE TABLE delivery_obligations (
                obligation_id TEXT, session_key TEXT, owner_started_at INTEGER, created_at REAL,
                platform TEXT, adapter_profile TEXT, state TEXT, attempts INTEGER, owner_pid INTEGER,
                chat_id TEXT, thread_id TEXT, content TEXT)""")
            db.execute("""INSERT INTO delivery_obligations VALUES (?,?,54321,?,'feishu','profile',
                       'attempting',1,?,'chat','thread','private-content')""",
                       (self.oid, self.route.session, time.time(), os.getpid()))

    def remember(self):
        return remember(self.home, self.oid, "profile", self.write)

    def get(self, **overrides):
        return lookup(**{**self.args, **overrides})

    def change(self, file, sql, params=()):
        with closing(sqlite3.connect(file)) as db, db:
            db.execute(sql, params)

    def test_replay_only_under_exact_reclaim_no_plaintext_or_sender(self):
        self.assertIsNone(self.get())
        self.assertTrue(self.remember())
        restored = self.get()
        self.assertEqual((restored.nonce, restored.target, restored.owner.anchor),
                         (self.write.nonce, "om_outgoing", "om_root"))
        self.assertEqual(restored.owner.actor, "")
        self.assertEqual(self.cache.stat().st_mode & 0o077, 0)
        self.assertEqual(self.cache.parent.stat().st_mode & 0o077, 0)
        self.assertNotIn(b"private-", self.cache.read_bytes())
        for k in ("app", "profile", "chat", "thread", "content", "payload"):
            with self.subTest(key=k):
                self.assertIsNone(self.get(**{k: "changed"}))
        self.assertIsNone(self.get(started=lambda pid: None))
        self.assertIsNone(self.get(started=lambda pid: 11111))
        self.assertIsNone(self.get(compute=lambda *args: "not-this-turn"))

    def test_typed_receipt_requires_exact_metrics_and_never_caches_live_text(self):
        facts = Facts((Step("read_file", "success", 42),), "demo", "custom", 218, 8, 184, 128000)
        self.write = replace(self.write, facts=facts)
        self.assertFalse(remember(self.home, self.oid, "profile",
                                  replace(self.write, facts=replace(facts, thinking="private-thought"))))
        self.assertTrue(self.remember())
        self.assertIsNone(self.get())
        self.assertIsNone(self.get(project_facts=lambda seconds, info: "different"))
        self.assertFalse(remember(self.home, self.oid, "profile",
                                  replace(self.write, facts=replace(facts, input_tokens=999))))
        def project(seconds, info):
            return "private-card" if (seconds, info) == (0, facts) else None

        self.assertEqual(self.get(project_facts=project).facts, facts)
        self.assertNotIn(b"private-", self.cache.read_bytes())
        self.change(self.cache, "UPDATE receipts SET payload=?", (replace(facts, output_tokens=100).dump(),))
        self.assertIsNone(self.get(project_facts=project))

    def test_frozen_footer_rebuilds_exact_payload_without_storing_text(self):
        self.write = replace(self.write, seconds=52, payload_hash=digest("private-52"))
        self.assertTrue(self.remember())
        self.assertFalse(remember(self.home, self.oid, "profile", replace(self.write, seconds=53)))
        self.assertIsNone(self.get(payload=lambda seconds: "wrong"))
        restored = self.get(payload=lambda seconds: f"private-{seconds}")
        self.assertEqual(restored.seconds, 52)
        self.assertEqual(restored.payload_hash, self.write.payload_hash)
        self.assertNotIn(b"private-", self.cache.read_bytes())
        self.change(self.cache, "UPDATE receipts SET payload=?", (replace(self.write, seconds=999).stamp,))
        self.assertIsNone(self.get(payload=lambda seconds: "private-52"))

    def test_a2_untimed_payload_does_not_turn_into_a_styled_create(self):
        self.assertTrue(self.remember())
        self.assertIsNone(self.get(payload=lambda _: "new-card"))
        previous = self.get(payload=lambda seconds: "private-card" if seconds == 0 else None)
        self.assertEqual((previous.seconds, previous.nonce), (0, self.write.nonce))

    def test_not_a_pending_row_or_original_attempt(self):
        self.assertTrue(self.remember())
        for field, new in (("state", "pending"), ("state", "delivered"), ("attempts", 0),
                           ("owner_pid", os.getpid() + 1), ("platform", "other"),
                           ("session_key", "other-session")):
            with self.subTest(field=field), closing(sqlite3.connect(self.db)) as db, db:
                old = db.execute(f"SELECT {field} FROM delivery_obligations").fetchone()[0]
                db.execute(f"UPDATE delivery_obligations SET {field}=?", (new,))
                db.commit()
                self.assertIsNone(self.get())
                db.execute(f"UPDATE delivery_obligations SET {field}=?", (old,))
        self.change(self.db, "INSERT INTO delivery_obligations SELECT * FROM delivery_obligations")
        self.assertIsNone(self.get())

    def test_malformed_or_retargeted_cache_does_not_edit(self):
        self.assertTrue(self.remember())
        for field, new in (("target", "om_unrelated"), ("anchor", "om_unrelated"),
                           ("nonce", str(uuid4())), ("incoming", "om_unrelated"),
                           ("payload", b"invalid"), ("created", time.time() + 200)):
            with self.subTest(field=field), closing(sqlite3.connect(self.cache)) as db, db:
                old = db.execute(f"SELECT {field} FROM receipts").fetchone()[0]
                db.execute(f"UPDATE receipts SET {field}=?", (new,))
                db.commit()
                self.assertIsNone(self.get())
                db.execute(f"UPDATE receipts SET {field}=?", (old,))
        self.cache.write_bytes(b"corrupt")
        self.assertIsNone(self.get())
        self.assertFalse(self.remember())

    def test_repeated_registration_can_never_extend_the_window(self):
        self.assertTrue(self.remember())
        earlier = time.time()
        with patch("plugin.receipts.time.time", return_value=earlier + 20):
            self.change(self.db, "UPDATE delivery_obligations SET created_at=?", (time.time(),))
            self.assertTrue(self.remember())
            self.assertIsNotNone(self.get())
        with patch("plugin.receipts.time.time", return_value=earlier + TTL + 1):
            self.assertIsNone(self.get())

    def test_full_cache_preserves_original(self):
        with patch("plugin.receipts.LIMIT", 1):
            self.assertTrue(self.remember())
            self.assertFalse(remember(self.home, self.oid, "profile",
                                      Write(self.route, "", str(uuid4()), self.write.payload_hash)))
            self.assertFalse(remember(self.home, "different", "profile", self.write))
            self.assertEqual(self.get().nonce, self.write.nonce)

    def test_unsafe_directory_file_and_ledger_are_not_followed(self):
        outside = self.home / "other"
        outside.mkdir()
        self.cache.parent.symlink_to(outside)
        self.assertFalse(self.remember())
        self.assertEqual(list(outside.iterdir()), [])
        self.cache.parent.unlink()
        self.cache.parent.mkdir(mode=0o700)
        self.cache.symlink_to(self.db)
        self.assertFalse(self.remember())
        self.cache.unlink()
        self.assertTrue(self.remember())
        self.cache.chmod(0o644)
        self.assertIsNone(self.get())
        self.cache.chmod(0o600)
        self.db.rename(outside / "test")
        self.db.symlink_to(outside / "test")
        self.assertIsNone(self.get())

    def test_stamped_style_survives_changed_layout(self):
        style = {"layout": "mist", "footer_fields": ["context"], "over_limit": "segmented"}
        self.write = replace(self.write, style=style)
        self.assertTrue(self.remember())
        self.assertIsNone(self.get())
        self.assertIsNone(self.get(project_style=lambda *args: "wrong"))
        self.assertEqual(self.get(project_style=lambda sec, info, frozen: self.args["payload"] if frozen == style else None).style, style)

    def test_motion_is_bound_to_same_target_and_sequence(self):
        self.write = replace(self.write, style={"streaming_mode": True}, entity=("card-id_1", 31, True))
        self.assertTrue(self.remember())
        self.assertIsNone(self.get())
        read = self.get(project_style=lambda *args: self.args["payload"])
        self.assertEqual(read.entity, self.write.entity)
        self.assertEqual(read.target, "om_outgoing")
        for entity in (("other", -1, False), ("bad/id", 4, True), ("card", True, True), ("card", 1, "on")):
            with self.assertRaises(ValueError):
                _ = replace(self.write, entity=entity).stamp
        with self.assertRaises(ValueError):
            _ = replace(self.write, target="").stamp

    def test_confirmed_reentry_needs_no_host_db_and_never_refreshes_ttl(self):
        from plugin.receipts import confirm, live_receipt
        self.db.unlink()
        self.assertTrue(self.remember())
        args = self.home, "profile", self.route, self.oid
        confirm(*args, "om_done")
        self.assertEqual(live_receipt(*args), "om_done")
        for field in self.route.__dataclass_fields__:
            other = replace(self.route, **{field: "different"})
            self.assertIsNone(live_receipt(self.home, "profile", other, self.oid))
        self.assertIsNone(live_receipt(self.home, "profile", self.route, "different"))
        self.assertIsNone(live_receipt(self.home, "other", self.route, self.oid))
        self.assertNotIn(b"private-", self.cache.read_bytes())
        now = time.time()
        with patch("plugin.receipts.time.time", return_value=now + 10):
            confirm(*args, "om_changed")
            self.assertEqual(live_receipt(*args), "om_done")
        with patch("plugin.receipts.time.time", return_value=now + TTL + 1):
            self.assertIsNone(live_receipt(*args))
        self.assertFalse(self.db.exists())

    def test_unverified_cold_replay_is_not_an_ack(self):
        self.assertTrue(self.remember())
        self.change(self.db, "UPDATE delivery_obligations SET state='in_flight'")
        self.assertIsNone(self.get())
        self.change(self.db, "UPDATE delivery_obligations SET state='attempting'")
        self.assertIsNotNone(self.get())
        self.change(self.db, "ALTER TABLE delivery_obligations RENAME COLUMN owner_started_at TO owner_start_time")
        self.assertIsNone(self.get())
