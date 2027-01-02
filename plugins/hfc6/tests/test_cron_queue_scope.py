"""Queue provenance must be current, process-local, exact and read-only."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from threading import RLock
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from plugin import cron_queue_scope as c


@unittest.skipUnless(os.name == "posix", "POSIX queue proof")
class QueueScopeTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.path = self.home / "cron" / "deliveries.db"
        self.path.parent.mkdir(mode=0o700)
        with sqlite3.connect(self.path) as db:
            db.execute("""CREATE TABLE deliveries(execution_id TEXT PRIMARY KEY, job_json TEXT,
                       content TEXT, for_failure INTEGER, status TEXT,
                       owner_process_id TEXT, owner_pid INTEGER)""")
        self.path.chmod(0o600)
        self.queue = SimpleNamespace(_lock=RLock(), _ACTIVE_DELIVERIES=set(),
                                     _PROCESS_ID="owner", queue_path=lambda home: self.path)
        host = SimpleNamespace(get_hermes_home=lambda: self.home,
                               get_process_hermes_home=lambda: self.home)
        profiles = SimpleNamespace(current_profile_name=lambda _: "default")
        self.redactor = SimpleNamespace(_redact_cron_payload=lambda text, _: text.replace("SECRET", "[REDACTED]"))
        base = SimpleNamespace(BasePlatformAdapter=SimpleNamespace(extract_media=lambda t: ([], t)))
        cron = ModuleType("cron")
        cron.delivery_queue = self.queue
        modules = {"cron": cron, "cron.delivery_queue": self.queue,
                   "cron.scheduler_delivery": self.redactor, "gateway.platforms.base": base,
                   "hermes_cli.profiles": profiles, "hermes_constants": host,
                   "agent.delegation_context": SimpleNamespace(is_delegated_child_context=lambda: False)}
        self.enterContext(patch.dict(sys.modules, modules))
        self.enterContext(patch.object(c, "_BOUND", {}))

    def insert(self, eid="e1", sid="s1", *, status="delivering", owner="owner",
               pid=None, failure=0, embedded=None, body="report", **facts):
        job = {"id": "job", "execution_id": embedded or eid, "_run_session_id": sid,
               "name": "Name", "deliver": "origin",
               "origin": {"platform": "feishu", "chat_id": "oc_chat"},
               "prompt": "not part of identity"}
        job.update(facts)
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT OR REPLACE INTO deliveries VALUES(?,?,?,?,?,?,?)",
                       (eid, json.dumps(job), body, failure, status, owner, pid or os.getpid()))
        self.queue._ACTIVE_DELIVERIES.add(eid)

    def scope(self, session="s1", chat="oc_chat", thread="", text="report"):
        return c.scope("job", session, chat, thread, text)

    def test_real_readonly_sql_exact_scope_and_no_cache_until_bind(self):
        self.insert()
        before = self.path.read_bytes()
        home, execution, proof = self.scope()
        self.assertEqual((home, execution.execution_id, proof), (self.home, "e1", "fresh"))
        self.assertEqual(c._BOUND, {})
        self.assertIs(c.bind(home, execution, "oc_chat", ""), execution)
        self.assertIs(self.scope()[1], execution)
        self.assertEqual(self.path.read_bytes(), before)

    def test_inactive_wrong_owner_bad_status_failure_and_mismatched_job(self):
        cases = ({"status": "pending"}, {"status": "delivered"}, {"owner": "other"},
                 {"failure": 1}, {"pid": os.getpid() + 1}, {"embedded": "e2"},
                 {"no_agent": True}, {"_delivery_failure_notice": True}, {"id": "other"})
        for facts in cases:
            with self.subTest(facts=facts):
                self.insert(**facts)
                self.assertIsNone(self.scope())
        self.insert()
        self.queue._ACTIVE_DELIVERIES.clear()
        self.assertIsNone(self.scope())

    def test_session_route_and_content_are_exact(self):
        self.insert()
        for kw in ({"session": "wrong"}, {"chat": "oc_other"}, {"thread": "omt_other"}, {"text": "other"}):
            self.assertIsNone(self.scope(**kw))
        self.insert(deliver="all")
        self.assertIsNone(self.scope())
        self.insert(deliver=["origin", "local"])
        self.assertEqual(self.scope()[2], "fresh")

    def test_wrapped_redacted_payload_and_topic(self):
        self.insert(body="SECRET", origin={"platform": "feishu", "chat_id": "oc_chat", "thread_id": "omt_x"})
        self.assertIsNone(self.scope(text="SECRET", thread="omt_x"))
        self.assertEqual(self.scope(text="[REDACTED]", thread="omt_x")[2], "fresh")
        body = ('Cronjob Response: Name\n(job_id: job)\n-------------\n\n[REDACTED]\n\n'
                'To stop or manage this job, send me a new message (e.g. "stop reminder Name").')
        self.assertEqual(self.scope(text=body, thread="omt_x")[2], "fresh")
        self.assertIsNone(self.scope(text=body))

    def test_ambiguous_queue_and_job_only_fallback(self):
        self.insert("e1", "s1")
        self.insert("e2", "s2")
        for session in ("s1", "s2"):
            home, execution, proof = self.scope(session)
            self.assertEqual(proof, "fresh")
            self.assertIs(c.bind(home, execution, "oc_chat", ""), execution)
        self.assertEqual(c.fallback_scope("job", None, "oc_chat", "", "report")[2], "ambiguous")
        self.assertEqual(c.fallback_scope("job", "s1", "oc_chat", "", "report")[1].execution_id, "e1")
        self.insert("e3", "s1")
        self.assertEqual(self.scope("s1")[2], "ambiguous")

    def test_missing_queue_reconciles_only_prior_active_fire(self):
        self.insert()
        home, execution, _ = self.scope()
        self.assertIsNone(c.fallback_scope("job", None, "oc_chat", "", "report"))
        c.bind(home, execution, "oc_chat", "")
        with patch.object(c, "_rows", side_effect=sqlite3.OperationalError("synthetic")):
            self.assertEqual(self.scope()[2], "cached")
            self.assertEqual(c.fallback_scope("job", None, "oc_chat", "", "report")[2], "cached")
            self.queue._ACTIVE_DELIVERIES.add("unknown")
            self.assertEqual(c.fallback_scope("job", None, "oc_chat", "", "report")[2], "ambiguous")
            self.queue._ACTIVE_DELIVERIES.clear()
            self.assertIsNone(self.scope())
            self.assertIsNone(c.fallback_scope("job", None, "oc_chat", "", "report"))

    def test_unowned_and_unsafe_queue_file(self):
        self.insert()
        self.path.chmod(0o644)
        self.assertIsNone(self.scope())
        self.path.chmod(0o600)
        actual = self.home / "actual.db"
        self.path.rename(actual)
        self.path.symlink_to(actual)
        self.assertIsNone(self.scope())


if __name__ == "__main__":
    unittest.main()
