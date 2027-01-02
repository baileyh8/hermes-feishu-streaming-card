"""Read-only proof of a claimed, locally draining Hermes Cron delivery.

The native provider does not patch or rebind Hermes' execution ContextVar.
A queued fire's unique identity comes from the host's own live claim, exact
job/run-session and canonical route/payload, not a free-form metadata guess.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
import json
import os
import sqlite3
import stat
from threading import Lock

MAX_ACTIVE = 64
MAX_RAW = 32768
MAX_BOUND = 4096
_LOCK = Lock()


@dataclass(frozen=True)
class QueueExecution:
    execution_id: str
    job_id: str
    profile: str
    session_id: str


# Keep a stable object for the same active fire, so the receipt memory bridge
# still reconciles a fallback if the queue or receipt DB becomes unreadable.
_BOUND: dict[tuple, QueueExecution] = {}


def _id(value):
    return isinstance(value, str) and 0 < len(value) <= 256


def _route_matches(deliver, deliver_type, origin_platform, origin_chat, origin_thread, chat, thread):
    # Only accept addresses directly proved by the queued snapshot. Do not
    # resolve home/broadcast aliases, relay or dynamically opened topics here.
    if not isinstance(deliver, str):
        return False
    if deliver_type == "array":
        try:
            parts = json.loads(deliver)
        except (TypeError, ValueError):
            return False
        if not isinstance(parts, list) or any(not isinstance(p, str) for p in parts):
            return False
        deliver = ",".join(parts)
    elif deliver_type != "text":
        return False
    lanes = {s.strip() for s in deliver.split(",")}
    if ("origin" in lanes and origin_platform == "feishu"
            and origin_chat == chat and (origin_thread or "") == thread):
        return True
    return "feishu:" + chat + (":" + thread if thread else "") in lanes


def _content_matches(body, name, job_id, content):
    # Match exactly the two host-supported wrap modes after the host's own
    # MEDIA extraction + forced redaction + trim. Never log stored body/name.
    if not isinstance(body, str) or len(body) > MAX_RAW or not isinstance(name, str):
        return False
    from cron.scheduler_delivery import _redact_cron_payload
    from gateway.platforms.base import BasePlatformAdapter
    wrapped = (f"Cronjob Response: {name}\n(job_id: {job_id})\n-------------\n\n{body}\n\n"
               f'To stop or manage this job, send me a new message (e.g. "stop reminder {name}").')
    for text in (body, wrapped):
        _, cleaned = BasePlatformAdapter.extract_media(text)
        if _redact_cron_payload(cleaned, "delivery content").strip() == content:
            return True
    return False


def _active(queue):
    with queue._lock:
        ids = frozenset(queue._ACTIVE_DELIVERIES)
    if any(not _id(i) for i in ids):
        return None
    return ids


def _rows(home, queue, active, job_id, session_id):
    # Use a URI in read-only mode; do not call host get_status() (opens/creates
    # or migrates the database). Confirm canonical, private existing file.
    path = queue.queue_path(home)
    if path != home / "cron" / "deliveries.db" or path.parent.is_symlink():
        return []
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1
            or st.st_uid != os.getuid() or st.st_mode & 0o077):
        return []
    placeholders = ",".join("?" for _ in active)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
        db.execute("PRAGMA query_only=ON")
        # Project only delivery fields; neither the job prompt nor the full
        # JSON record is returned. Limit rows and size before decoding text.
        return db.execute(
            f"""SELECT execution_id, json_extract(job_json,'$.execution_id'),
                       json_extract(job_json,'$.deliver'), json_type(job_json,'$.deliver'),
                       json_extract(job_json,'$.origin.platform'),
                       json_extract(job_json,'$.origin.chat_id'),
                       json_extract(job_json,'$.origin.thread_id'),
                       coalesce(json_extract(job_json,'$.name'),json_extract(job_json,'$.id')),
                       content
                FROM deliveries
                WHERE status='delivering' AND for_failure=0 AND owner_process_id=?
                  AND owner_pid=? AND execution_id IN ({placeholders})
                  AND json_extract(job_json,'$.id')=?
                  AND (? IS NULL OR json_extract(job_json,'$._run_session_id')=?)
                  AND coalesce(json_extract(job_json,'$.no_agent'),0)=0
                  AND coalesce(json_extract(job_json,'$._delivery_failure_notice'),0)=0
                  AND length(content)<=? AND length(job_json)<=262144 LIMIT 2""",
            (queue._PROCESS_ID, os.getpid(), *sorted(active), job_id, session_id, session_id, MAX_RAW),
        ).fetchall()


def scope(job_id, session_id, chat, thread, content):
    """Return (home, execution, proof), or None. Cached proof is for
    receipt reconciliation only, and only while the host still drains the
    exact claimed execution. No new card can begin on cached proof.
    """
    if os.name != "posix" or not all(_id(x) for x in (job_id, session_id, chat)):
        return None
    if not isinstance(thread, str) or len(thread) > 256 or not isinstance(content, str):
        return None
    try:
        from agent.delegation_context import is_delegated_child_context
        from cron import delivery_queue as queue
        from hermes_cli.profiles import current_profile_name
        from hermes_constants import get_hermes_home, get_process_hermes_home

        home = get_hermes_home().resolve()
        if home != get_process_hermes_home().resolve() or is_delegated_child_context():
            return None
        profile = current_profile_name("default")
        if not _id(profile):
            return None
        active = _active(queue)
        if active is None:
            return None
        key = (home, profile, job_id, session_id, chat, thread)
        with _LOCK:
            for old, execution in list(_BOUND.items()):
                if execution.execution_id not in active:
                    _BOUND.pop(old, None)
            remembered = _BOUND.get(key)
        if not active:
            return None
        if len(active) > MAX_ACTIVE:
            return (home, remembered, "cached") if remembered else None
        try:
            rows = _rows(home, queue, active, job_id, session_id)
        except (OSError, sqlite3.Error, TypeError, ValueError):
            rows = []
        # Ambiguous simultaneous fires cannot start any card. If this exact
        # send already attempted, reconcile only its remembered receipt.
        if len(rows) != 1:
            return (home, remembered, "ambiguous" if rows else "cached") if remembered else None
        execution_id, embedded_id, deliver, deliver_type, op, oc, ot, name, body = rows[0]
        if not _id(execution_id) or embedded_id != execution_id:
            return (home, remembered, "ambiguous") if remembered else None
        if remembered and remembered.execution_id != execution_id:
            return home, remembered, "ambiguous"
        if not _route_matches(deliver, deliver_type, op, oc, ot, chat, thread) or not _content_matches(body, name, job_id, content):
            return (home, remembered, "cached") if remembered else None
        # Verify the process still owns this exact active claim after the
        # readonly query. Never infer a fire from a historical queue row.
        latest = _active(queue)
        if latest is None or execution_id not in latest:
            return None
        # Merely recognizing a queue row does not reserve memory state. Bind
        # only when the caller reconciles or attempts a card, not when policy
        # opted out or the report was too large.
        return home, remembered or QueueExecution(execution_id, job_id, profile, session_id), "fresh"
    except (ImportError, AttributeError, TypeError, ValueError, OSError, sqlite3.Error):
        return None


def bind(home, execution, chat, thread):
    if not isinstance(execution, QueueExecution):
        return execution
    try:
        from cron import delivery_queue as queue

        active = _active(queue)
        if active is None or execution.execution_id not in active:
            return None
        key = (home, execution.profile, execution.job_id, execution.session_id, chat, thread)
        with _LOCK:
            for old, value in list(_BOUND.items()):
                if value.execution_id not in active:
                    _BOUND.pop(old, None)
            if key not in _BOUND and (len(_BOUND) >= MAX_BOUND or len(active) > MAX_ACTIVE):
                return None
            prior = _BOUND.setdefault(key, execution)
            return prior if prior == execution else None
    except (ImportError, AttributeError, TypeError, ValueError):
        return None


def fallback_scope(job_id, session_id, chat, thread, content):
    """The standalone host lane forwards the job id, and newer Hermes also
    forwards the run session. For older job-only fallback, use exclusively
    a previously witnessed active route, never start a card. If another
    active execution could own that same job, surface uncertainty.
    """
    if session_id is not None:
        return scope(job_id, session_id, chat, thread, content)
    if os.name != "posix" or not all(_id(x) for x in (job_id, chat)):
        return None
    try:
        from agent.delegation_context import is_delegated_child_context
        from cron import delivery_queue as queue
        from hermes_cli.profiles import current_profile_name
        from hermes_constants import get_hermes_home, get_process_hermes_home

        home = get_hermes_home().resolve()
        if home != get_process_hermes_home().resolve() or is_delegated_child_context():
            return None
        profile = current_profile_name("default")
        active = _active(queue)
        if active is None or not active:
            return None
        with _LOCK:
            remembered = [execution for key, execution in _BOUND.items()
                          if key[:3] == (home, profile, job_id)
                          and key[4:] == (chat, thread)
                          and execution.execution_id in active]
        if not remembered:
            return None
        if len(remembered) != 1:
            return home, remembered[0], "ambiguous"
        execution = remembered[0]
        # Without the run-session metadata an older host cannot distinguish
        # two simultaneously claimed deliveries of the same job (including a
        # failure notice). Only the sole process-local active claim can be
        # reconciled affirmatively. Under ambiguity, do not claim success or
        # blindly send a second copy.
        if active == {execution.execution_id}:
            return home, execution, "cached"
        return home, execution, "ambiguous"
    except (ImportError, AttributeError, TypeError, ValueError, OSError, sqlite3.Error):
        return None
