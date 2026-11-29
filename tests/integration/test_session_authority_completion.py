"""Pinned native admission/waiter and rendered delivery; I/O/DB ports are fake.

A real Session Authority SQLite test is separate from this call-chain harness.
"""

import ast
import asyncio
import builtins
from contextlib import asynccontextmanager, contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from functools import lru_cache
import gzip
import hashlib
import json
import logging
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
from types import CodeType, FunctionType, ModuleType, SimpleNamespace

import pytest

from hermes_feishu_card import hook_runtime as h
from hermes_feishu_card import completion_diagnostics as diagnostics
from hermes_feishu_card.install.decomposed_ownership import render


FIXTURE = Path(__file__).parents[1] / "fixtures/session_authority_5fc490e.json"
NEW_FIXTURE = FIXTURE.with_name("session_authority_0224.json")
V0225_FIXTURE = FIXTURE.with_name("session_authority_0225.json")
V0226_FIXTURE = FIXTURE.with_name("session_authority_0226.json")
ISSUE471_FIXTURE = FIXTURE.with_name("session_authority_9b904.json")


def successful_post_receipt(payload):
    if payload.get("data", {}).get("require_delivery_receipt") is True:
        return {"ok": True, "applied": True, "delivery": {"outcome": "delivered"},
                "event_id": payload["event_id"], "request_digest": h.terminal_request_digest(payload)}
    return {"ok": True, "applied": True}


def load_sources(fixture=FIXTURE):
    manifest = json.loads(fixture.read_text())
    compressed = fixture.with_suffix(".json.gz").read_bytes()
    assert hashlib.sha256(compressed).hexdigest() == manifest["archive_sha256"]
    files = json.loads(gzip.decompress(compressed))["files"]
    assert {
        k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()
    } == manifest["files"]
    return files


@lru_cache(maxsize=4)
def _rendered_source_template(source_items):
    # Only the unmodified runtime harness uses this immutable, full-content cache.
    # Renderer/patcher fault tests must call render directly or clear before and
    # after injection to avoid masking faults or retaining injected outputs.
    return tuple(render(dict(source_items)).items())


def _issue471_pinned_root():
    root = os.environ.get("HFC_UPSTREAM_ISSUE471_9B904_ROOT")
    if not root:
        if os.environ.get("HFC_REQUIRE_ISSUE471_PIN") == "1":
            pytest.fail("required issue 471 pinned checkout is missing")
        pytest.skip("exact issue 471 checkout not supplied")
    return Path(root)


def test_v0226_snapshot_matches_pinned_checkout():
    value = os.environ.get("HFC_UPSTREAM_0226_ROOT")
    if not value:
        if os.environ.get("HFC_REQUIRE_0226_PIN") == "1":
            pytest.fail("required v0.22.6 pinned checkout is missing")
        pytest.skip("exact v0.22.6 checkout not supplied")
    root = Path(value)
    assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                   text=True).strip() == "f0d94882e89ab8d4098b5bb2f166adfb9ee0a0ab"
    for name, raw in load_sources(V0226_FIXTURE).items():
        assert (root / name).read_bytes() == raw.encode("utf-8"), name


def test_v0226_required_checkout_cannot_silently_skip(monkeypatch):
    monkeypatch.delenv("HFC_UPSTREAM_0226_ROOT", raising=False)
    monkeypatch.setenv("HFC_REQUIRE_0226_PIN", "1")
    with pytest.raises(pytest.fail.Exception, match="required v0.22.6 pinned checkout is missing"):
        test_v0226_snapshot_matches_pinned_checkout()


def test_issue471_snapshot_matches_pinned_checkout():
    root = _issue471_pinned_root()
    expected = json.loads(ISSUE471_FIXTURE.read_text())
    head = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    assert head == expected["commit"] == "9b904dcc22c23fe8b82834339bbdd96495072e59"
    for name, raw in load_sources(ISSUE471_FIXTURE).items():
        assert (root / name).read_bytes() == raw.encode("utf-8"), name


def test_issue471_required_checkout_cannot_silently_skip(monkeypatch):
    monkeypatch.delenv("HFC_UPSTREAM_ISSUE471_9B904_ROOT", raising=False)
    monkeypatch.setenv("HFC_REQUIRE_ISSUE471_PIN", "1")
    with pytest.raises(pytest.fail.Exception, match="required issue 471 pinned checkout is missing"):
        test_issue471_snapshot_matches_pinned_checkout()


def test_issue471_writer_contract_rejects_before_child(tmp_path, monkeypatch):
    from hermes_feishu_card.install import plugin_config_bytes

    root = _issue471_pinned_root()
    home, state = tmp_path / "home", tmp_path / "state"
    home.mkdir()
    state.mkdir()
    original = b"# original bytes\r\nplugins: {}\r\n"
    (home / "config.yaml").write_bytes(original)

    def forbidden(*args, **kwargs):
        pytest.fail("unknown writer must not start a child")

    monkeypatch.setattr(plugin_config_bytes.subprocess, "run", forbidden)
    with pytest.raises(plugin_config_bytes.ConfigBytesRefused, match="contract is unknown"):
        plugin_config_bytes.plan_enabled_bytes(
            root=root, python=Path(sys.executable), home=home, state_dir=state,
            before=original, desired={}, enabled_before=False,
        )
    assert (home / "config.yaml").read_bytes() == original
    assert not list(state.iterdir())


def functions(raw, names, namespace, filename):
    # Match normal module execution. Python 3.9 FunctionType globals need
    # explicit builtins even when no default expression has called eval().
    namespace.setdefault("__builtins__", builtins.__dict__)
    nodes = [
        n
        for n in ast.walk(ast.parse(raw))
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names
    ]
    assert len(nodes) == len(names)
    compiled = compile(raw, filename, "exec", dont_inherit=True)

    def find(code, name):
        for value in code.co_consts:
            if isinstance(value, CodeType):
                if value.co_name == name:
                    return value
                found = find(value, name)
                if found is not None:
                    return found
        return None

    for node in nodes:
        defaults = tuple(
            eval(compile(ast.Expression(value), filename, "eval"), namespace)
            for value in node.args.defaults
        )
        function = FunctionType(
            find(compiled, node.name), namespace, node.name, defaults or None
        )
        function.__kwdefaults__ = {
            arg.arg: eval(compile(ast.Expression(value), filename, "eval"), namespace)
            for arg, value in zip(node.args.kwonlyargs, node.args.kw_defaults)
            if value is not None
        }
        namespace[node.name] = function


@dataclass
class Source:
    platform: str = "feishu"
    chat_id: str = "chat-a"
    thread_id: str = "omt_thread-a"
    user_id: str = "ou_sender-a"
    profile_id: str = "default"
    chat_type: str = "p2p"
    message_id: str = None


@dataclass
class Event:
    source: Source = field(default_factory=Source)
    message_id: str = "ingress-a"
    text: str = "question"
    metadata: dict = field(default_factory=dict)
    internal: bool = False

    def get_command(self):
        return None


class RuntimeErrorPort(Exception):
    pass


async def noop(*args, **kwargs):
    pass


@pytest.fixture(
    params=[FIXTURE, NEW_FIXTURE, V0225_FIXTURE, ISSUE471_FIXTURE, V0226_FIXTURE],
    ids=["5fc", "0224", "0225", "9b904", "0226"],
)
def harness(tmp_path, monkeypatch, request):
    from hermes_feishu_card import admission_completion as ac

    private_home = tmp_path / "private-home"
    private_home.mkdir()
    monkeypatch.setenv("HOME", str(private_home))
    monkeypatch.setenv("HERMES_HOME", str(private_home / ".hermes"))
    monkeypatch.setenv("HERMES_FEISHU_CARD_STATE_DIR", str(tmp_path / "sidecar-state"))
    fixture_path = request.param[0] if isinstance(request.param, tuple) else request.param
    files = load_sources(fixture_path)
    for path, raw in files.items():
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Admission verifies exact source bytes; Windows text writes translate LF.
        dest.write_bytes(raw.encode("utf-8"))
    from hermes_feishu_card.install.source_layout import DECOMPOSED_SOURCE_TARGETS

    source_items = tuple((k, files[k].encode()) for k in DECOMPOSED_SOURCE_TARGETS
                         if k in files)
    rendered = dict(_rendered_source_template(source_items))
    result = SimpleNamespace(
        posts=[],
        native=[],
        ledger=[],
        attachments=[],
        staged=[],
        body="complete answer",
        media=[],
        images=[],
        files=[],
        before_extract=lambda: None,
        before_deliver=lambda: None,
        fail_attachments=False,
        tts=False,
        tts_calls=[],
        api_calls=1,
        rebuild_source=False,
        mutate_source=lambda source: None,
        before_response=noop,
        footer="",
        real_post=h._post_json_response,
        real_gate=h._policy_gate_async,
        rendered=rendered,
    )
    h.reset_runtime_state()
    monkeypatch.setattr(
        h,
        "load_runtime_config",
        lambda: SimpleNamespace(
            enabled=True, event_url="http://127.0.0.1:1/events", timeout_seconds=0.2
        ),
    )
    monkeypatch.setattr(h, "_ensure_runtime_control_started", lambda *a: None)
    monkeypatch.setattr(h, "_flush_pending_deltas_for_local_vars", noop)

    async def gate(*a, **k):
        return h._PolicyGateResult(True, None)

    monkeypatch.setattr(h, "_policy_gate_async", gate)

    async def post(url, payload, timeout):
        result.posts.append(payload)
        return successful_post_receipt(payload)

    monkeypatch.setattr(h, "_post_json_response", post)
    monkeypatch.setattr(h, "_native_handoff_plan_fingerprint", lambda _: "f" * 64)
    monkeypatch.setattr(h, "_native_handoff_runtime_wrappers_ready", lambda _: True)
    globs = dict(
        asyncio=asyncio,
        contextlib=__import__("contextlib"),
        os=__import__("os"),
        logger=logging.getLogger(__name__),
        diagnostic_wake_muted=lambda _: False,
        stop_reply_clock=lambda *a: None,
        _reply_anchor_for_event=lambda e: e.message_id,
        _thread_metadata_for_event=lambda e: {"thread_id": e.source.thread_id},
        _mark_notify_metadata=lambda d: {**d, "notify": True},
        _strip_media_directives=lambda s: s,
        _ExtractedResponse=SimpleNamespace,
        EphemeralReply=type("EphemeralReply", (str,), {}),
        ProcessingOutcome=SimpleNamespace(
            SUCCESS="success", FAILURE="failure", CANCELLED="cancelled"
        ),
    )
    base_names = {
        "_process_message_background",
        "_send_final_text",
        "send_final_ledgered",
        "_extract_response_content",
    }
    functions(
        rendered["gateway/platforms/base.py"].decode(),
        base_names,
        globs,
        str(tmp_path / "gateway/platforms/base.py"),
    )
    base_module = ModuleType("gateway.platforms.base")
    base_module.__file__ = str(tmp_path / "gateway/platforms/base.py")
    base_module.BasePlatformAdapter = type(
        "BasePlatformAdapter", (), {n: globs[n] for n in base_names}
    )
    base_module.SendResult = SimpleNamespace
    base_module._thread_metadata_for_event = globs["_thread_metadata_for_event"]
    base_module._mark_notify_metadata = globs["_mark_notify_metadata"]
    monkeypatch.setitem(sys.modules, "gateway.platforms.base", base_module)
    functions(
        rendered["gateway/run_turn_persistence.py"].decode(),
        {"_hmwa_deliver_turn_response"},
        globs,
        str(tmp_path / "gateway/run_turn_persistence.py"),
    )

    class Adapter(base_module.BasePlatformAdapter):
        name = "feishu"
        _app_id = "synthetic-app"

        def __init__(self):
            self._active_sessions = {}
            self._pending_messages = {}
            self._expected_cancelled_tasks = set()
            self._streaming_tts_completed_turns = set()

        _start_typing_refresh = lambda *a: None
        _media_delivery_scope = lambda *a: nullcontext()
        _unwrap_ephemeral = lambda self, text: (text, 0)

        def extract_media(self, text):
            result.before_extract()
            return result.media, "" if result.media else text

        filter_media_delivery_paths = lambda self, media, **k: media
        extract_images = lambda self, text: (
            result.images,
            "" if result.images else text,
        )
        extract_local_files = lambda self, text: (
            result.files,
            "" if result.files else text,
        )
        filter_local_delivery_paths = lambda self, media, **k: media
        _wants_auto_tts = lambda *a: result.tts

        async def _synthesize_auto_tts(self, text):
            return [str(tmp_path / "owned-tts.wav")], None

        async def _play_tts_file(self, event, text, path, first, metadata, record):
            result.tts_calls.append(text)
            record(SimpleNamespace(success=True, message_id="tts-port"))
            return True

        pause_typing_for_chat = lambda *a: None
        _streaming_tts_turn_key = lambda *a, **k: ""
        _finish_session_task = lambda *a: None
        _final_delivery_adapter = lambda self, source: self
        _run_processing_hook = noop
        _release_turn_marker = noop
        _stop_typing_refresh = noop
        _fire_post_delivery_callback = noop
        _flush_text_debounce_now = noop
        _bounded_history_media_paths_for_session = noop

        async def _record_delivery_obligation(
            self, event, key, text, adapter, ephemeral
        ):
            result.ledger.append(("attempt", event.message_id, text))
            return "obligation-" + event.message_id

        async def _finalize_delivery_obligation(self, oid, sent, event, adapter):
            result.ledger.append(("final", event.message_id, sent.success))

        async def _send_with_retry(self, **kw):
            result.native.append(kw["content"])
            return SimpleNamespace(success=True, message_id="native")

        async def _deliver_attachments(self, event, extracted, metadata, **kw):
            if result.fail_attachments:
                raise RuntimeError("attachment I/O port failed")
            result.attachments.append(
                (
                    event.message_id,
                    extracted.images,
                    extracted.local_files,
                    extracted.media_files,
                )
            )

        async def _notify_turn_error(self, event, error):
            raise error

    adapter = Adapter()

    class Runner:
        _draining = False
        _delivery_adapter_for = lambda self, source: adapter
        _adapter_for_source = lambda self, source: adapter
        _should_send_voice_reply = lambda *a, **k: False
        _reply_anchor_for_event = lambda self, event: event.message_id
        _is_session_run_current = lambda self, key, generation: generation == 101
        _clear_durable_active_turn = noop

        async def _handle_message(self, event):
            source = event.source
            if result.rebuild_source:
                event.source = replace(source)
                result.mutate_source(event.source)
            replacement_source = await result.before_response(self, event, source)
            if replacement_source is not None:
                source = replacement_source
            reply_text = result.body
            if result.footer:
                reply_text = f"{reply_text}\n\n{result.footer}"
            reply = await globs["_hmwa_deliver_turn_response"](
                self,
                event,
                source,
                SimpleNamespace(session_id="physical-session"),
                "route-key",
                101,
                {
                    "final_response": result.body,
                    "completed": True,
                    "api_calls": result.api_calls,
                    "session_id": "physical-session",
                    "_hfc_observed_rate_scope": {
                        "session_id": "physical-session", "turn_id": "observed-turn"},
                },
                [],
                reply_text,
                result.footer,
                False,
            )
            result.staged.append(
                h._exact_completion_stage_for_current_task() is not None
            )
            return reply

    runner = Runner()
    adapter.gateway_runner = runner
    real_owner_gate = fixture_path in (ISSUE471_FIXTURE, V0226_FIXTURE) or isinstance(request.param, tuple)
    if not real_owner_gate:
        monkeypatch.setattr(
            ac,
            "_authority_current",
            lambda offer, started, require_current=True: (
                h._is_lower_hex("f" * 64, 64)
                and offer.runner() is runner
                and offer.adapter() is adapter
                and adapter._app_id == offer.app_id
                and ac.monotonic() < offer.expires
            ),
        )
    ingress = ModuleType("gateway.session_ingress")
    ingress.__file__ = str(tmp_path / "gateway/session_ingress.py")
    ingress.__dict__.update(
        asyncio=asyncio,
        replace=replace,
        logger=logging.getLogger(__name__),
        MessageEvent=Event,
        RuntimeStoreError=RuntimeErrorPort,
        _MARKER_FIELDS=(
            "_gateway_active_turn_session_key",
            "_gateway_active_turn_token",
        ),
        admission_author=ContextVar("author", default=None),
        executing_admission=ContextVar("executing", default=False),
        viewer_turn=ContextVar("viewer", default=None),
        busy_acceptance=ContextVar("accepted", default=None),
        busy_commit=ContextVar("commit", default=None),
        row_turn_author=lambda *a: None,
    )
    functions(
        files["gateway/session_ingress.py"],
        {
            "dispatch_shared_busy",
            "admit_message",
            "execute_admission",
            "deliver_response",
            "deliver_settled",
            "_hand_over_turn_marker",
            "_marker_adopters",
            "_move_marker",
            "_held_markers",
            "_registry",
            "waiter_replies",
            "_release_turn_marker",
        },
        ingress.__dict__,
        ingress.__file__,
    )

    async def scope(*a):
        return nullcontext()

    ingress._execution_scope = scope
    monkeypatch.setitem(sys.modules, "gateway.session_ingress", ingress)
    for name, values in {
        "hermes_state_runtime": dict(
            RuntimeStoreError=RuntimeErrorPort,
            get_session_admission=lambda db, **k: (
                db.row if real_owner_gate and db.row["admission_id"] == k["admission_id"]
                else {"status": "started"} if not real_owner_gate else None
            ),
        ),
        "gateway.session_completion_notes": dict(note_if_unviewed=noop),
        "gateway.session_policy": dict(policy_for_source=lambda *a: None),
        "gateway.session_managed_worker": dict(
            managed_policy=lambda *a: None, execute_managed=noop, admit_managed=noop
        ),
        "gateway.config": dict(
            Platform=SimpleNamespace(API_SERVER="api", LOCAL="local")
        ),
        "gateway.session_api_turn": dict(
            api_execution=ContextVar("api", default=None),
            prepare_api_execution=lambda *a: None,
        ),
        "gateway.session_results": dict(
            execution_result=ContextVar("result", default=None)
        ),
        "gateway.session_operator": dict(is_viewer_input=lambda _: False),
        "gateway.session_runtime_workers": dict(persist_work_count=lambda *a: None),
    }.items():
        module = ModuleType(name)
        module.__dict__.update(values)
        monkeypatch.setitem(sys.modules, name, module)
    auth_module = ModuleType("gateway.session_authority")
    auth_module.__file__ = str(tmp_path / "gateway/session_authority.py")
    auth_module.__dict__.update(
        asyncio=asyncio,
        contextlib=__import__("contextlib"),
        _log_drain_failure=lambda t: None,
        messaging_admission=ContextVar("messaging", default=None),
    )
    functions(
        files["gateway/session_authority.py"],
        {
            "_schedule",
            "_drain",
            "_resolve_settled_waiter",
            "_execute_claimed",
            "_stamp_claim",
        },
        auth_module.__dict__,
        auth_module.__file__,
    )
    auth_module.SessionAuthority = type(
        "SessionAuthority",
        (),
        {
            name: auth_module.__dict__[name]
            for name in (
                "_schedule",
                "_drain",
                "_resolve_settled_waiter",
                "_execute_claimed",
                "_stamp_claim",
            )
        },
    )
    monkeypatch.setitem(sys.modules, "gateway.session_authority", auth_module)

    if fixture_path == V0226_FIXTURE:
        from hermes_feishu_card.admission_topology_0226 import _FUNCTIONS
        lifecycle_modules = {}
        for module_name in ("gateway.session_producer_lifecycle",
                            "gateway.platforms.base_post_delivery",
                            "gateway.run_turn_followup_ack"):
            module = ModuleType(module_name)
            module.__file__ = str(tmp_path / (module_name.replace(".", "/") + ".py"))
            module.__dict__.update(asyncio=asyncio, contextlib=__import__("contextlib"),
                                   inspect=__import__("inspect"),
                                   ProcessingOutcome=globs["ProcessingOutcome"])
            functions(files[module_name.replace(".", "/") + ".py"],
                      {name.rsplit(".", 1)[-1] for name in _FUNCTIONS[module_name]},
                      module.__dict__, module.__file__)
            monkeypatch.setitem(sys.modules, module_name, module)
            lifecycle_modules[module_name] = module
        event_module = ModuleType("gateway.platforms.event")
        event_module.ProcessingOutcome = globs["ProcessingOutcome"]
        monkeypatch.setitem(sys.modules, "gateway.platforms.event", event_module)
        lifecycle_modules["gateway.run_turn_followup_ack"].BasePlatformAdapter = base_module.BasePlatformAdapter
        producer = lifecycle_modules["gateway.session_producer_lifecycle"]
        producer._Bracket = type("_Bracket", (), {name: getattr(producer, name)
                                                 for name in ("__init__", "stop_typing", "close")})
        producer.producer_turn = asynccontextmanager(producer.producer_turn)
        functions(files["gateway/session_ingress.py"],
                  set(_FUNCTIONS["gateway.session_ingress"]), ingress.__dict__, ingress.__file__)
        ingress._admission_scope = asynccontextmanager(ingress._admission_scope)
        ingress.producer_turn = producer.producer_turn
        ingress.close_producer_turn = producer.close_producer_turn
        ingress.ProcessingOutcome = globs["ProcessingOutcome"]
        ingress.nullcontext = nullcontext
        ingress.busy_turn_started = lambda *a: None  # DB/busy-arrival port
        ingress.note_busy_admitted = lambda *a: None
        ingress.settle_busy_arrival = lambda *a: None
        functions(files["gateway/session_authority.py"], {"_admitted", "_settle_cancelled"},
                  auth_module.__dict__, auth_module.__file__)
        for name in ("_admitted", "_settle_cancelled"):
            setattr(auth_module.SessionAuthority, name, getattr(auth_module, name))
        auth_module.mark_producer_admission = producer.mark_producer_admission
        auth_module.drop_producer_turn = producer.drop_producer_turn
        base_module.run_post_delivery_callback = lifecycle_modules[
            "gateway.platforms.base_post_delivery"].run_post_delivery_callback
        base_module._POST_DELIVERY_CALLBACK_TIMEOUT_SECONDS = 30.0
        functions(files["gateway/platforms/base.py"],
                  {"_split_post_delivery_entry", "send_typing", "on_processing_start"},
                  base_module.__dict__, base_module.__file__)
        for name in ("send_typing", "on_processing_start"):
            setattr(base_module.BasePlatformAdapter, name, getattr(base_module, name))
        secret_scope = ModuleType("agent.secret_scope")
        secret_scope._is_process_home = lambda *a: False  # private symbolic profile port
        monkeypatch.setitem(sys.modules, "agent.secret_scope", secret_scope)
        result.producer = producer
        result.post_delivery = lifecycle_modules["gateway.platforms.base_post_delivery"]

    class Authority:
        _schedule = auth_module._schedule
        _resolve_settled_waiter = auth_module._resolve_settled_waiter

        def __init__(self, event):
            self.runner = runner
            self.profile_id = "default"
            self.epoch = 9 if real_owner_gate else "epoch"
            self.db = type("DBPort", (), {})()
            self.instance_id = "port-instance"
            self.retiring = False
            self.ref = SimpleNamespace(session_id="authority-session")
            self.sessions = {self.ref.session_id: type("LivePort", (), {})()}
            self.sessions[self.ref.session_id].source = event.source
            self.sessions[self.ref.session_id].route = "route-key"
            self.sessions[self.ref.session_id].task = None
            self.sessions[self.ref.session_id].event_stream = SimpleNamespace(execution={})
            self.waiters = {}
            self.native_waiters = set()
            self.pending_results = {}
            self.pending_deliveries = {}
            self.executing = {}
            self.event = event
            self.row = {
                "admission_id": "admission-" + event.message_id,
                "generation": 7,
                "target_session_id": self.ref.session_id,
                "owner_epoch": self.epoch,
                "status": "queued",
                "payload": {
                    "native_text_v1": {
                        "source": {
                            "platform": "feishu",
                            "chat_id": event.source.chat_id,
                            "thread_id": event.source.thread_id,
                            "user_id": event.source.user_id,
                            "profile": event.source.profile_id,
                        },
                        "event": {"message_id": event.message_id},
                        "route": "route-key",
                    },
                    "text": event.text,
                },
            }
            if real_owner_gate:
                connection = sqlite3.connect(":memory:", check_same_thread=False)
                connection.execute(
                    "CREATE TABLE runtime_epoch(singleton INTEGER, epoch INTEGER, instance_id TEXT)"
                )
                connection.execute("INSERT INTO runtime_epoch VALUES(1, 9, 'port-instance')")
                self.db._read_ctx = lambda: nullcontext(connection)
                self.db.row = self.row
                result.connections.append(connection)
            if event.internal:
                # The pinned 0.22.5 automation path stores producer_identity's
                # JSON string in both the admission row and native envelope.
                self.row["principal_id"] = "automation:route-key"
                self.row["request_id"] = event.message_id
                self.row["payload"]["native_text_v1"]["automation"] = {
                    "identity": event.message_id,
                    "owner": self.ref.session_id,
                }
            ingress.restore_native = lambda *a: replace(
                self.event, source=replace(self.event.source)
            )

        async def admit_native(self, event):
            if real_owner_gate:
                self.sessions[self.ref.session_id].task = asyncio.create_task(
                    self._port_drain(self.ref)
                )
            else:
                self._schedule(self.ref)
            return SimpleNamespace(
                status="queued", admission_id=self.row["admission_id"], ref=self.ref
            )

        async def _port_drain(self, ref):
            live = self.sessions[ref.session_id]
            if real_owner_gate:
                live.task = asyncio.current_task()
                live.event_stream.execution = {
                    "authority_epoch": self.epoch,
                    "execution_generation": 7,
                    "admission_id": self.row["admission_id"],
                }
                self.row["status"] = "started"
            self.executing[ref.session_id] = 7
            try:
                reply = await ingress.execute_admission(self, ref, self.row)
            except BaseException as error:
                future = self.waiters.get(self.row["admission_id"])
                if future is not None and not future.done():
                    future.set_exception(error)
                raise
            finally:
                self.executing.pop(ref.session_id, None)
            if real_owner_gate:
                self.row.update(status="terminal", outcome="completed")
            result.before_deliver()
            await ingress.deliver_settled(self, self.row["admission_id"])
            await self._resolve_settled_waiter(self.row["admission_id"], reply)

        _drain = _port_drain

    result.connections = []
    if real_owner_gate:
        # The call-chain driver is a test port, but HFC's owner gate sees the
        # exact loaded native methods and reads its row and epoch independently.
        for name in ("_drain", "_execute_claimed", "_stamp_claim"):
            setattr(Authority, name, getattr(auth_module.SessionAuthority, name))

    result.adapter = adapter
    result.runner = runner
    result.ingress = ingress
    result.Authority = Authority
    yield result
    h.reset_runtime_state()
    for connection in result.connections:
        connection.close()


@pytest.mark.parametrize('fixture', [FIXTURE, NEW_FIXTURE, V0225_FIXTURE, ISSUE471_FIXTURE],
                         ids=['5fc', '0224', '0225', '9b904'])
def test_old_cohort_renders_without_background_source(fixture):
    from hermes_feishu_card.install.decomposed_ownership import _remove_target
    from hermes_feishu_card.install.source_layout import DECOMPOSED_SOURCE_TARGETS

    files = load_sources(fixture)  # Verify the complete cohort before selecting targets.
    assert 'gateway/run_background.py' not in files
    originals = {name: files[name].encode() for name in DECOMPOSED_SOURCE_TARGETS
                 if name in files}
    rendered = render(originals)
    assert set(rendered) == set(originals)
    assert 'gateway/run_background.py' not in rendered
    assert {name: _remove_target(name, raw) for name, raw in rendered.items()} == originals


def test_harness_rendered_templates_isolate_case_and_source_mutations(tmp_path):
    from hermes_feishu_card.install.source_layout import DECOMPOSED_SOURCE_TARGETS

    files = load_sources(ISSUE471_FIXTURE)
    source_items = tuple((k, files[k].encode()) for k in DECOMPOSED_SOURCE_TARGETS
                         if k in files)
    target = "gateway/platforms/base.py"

    @contextmanager
    def real_case(root):
        root.mkdir()
        with pytest.MonkeyPatch.context() as patch:
            generator = harness.__wrapped__(root, patch, SimpleNamespace(param=ISSUE471_FIXTURE))
            try:
                yield next(generator)
            finally:
                next(generator, None)

    with real_case(tmp_path / "first") as first:
        expected = first.rendered.copy()
        first_ingress = first.ingress
        first_globals = first.ingress.admit_message.__globals__
        first_path = Path(first.ingress.__file__)
        assert first_path.read_bytes() == files['gateway/session_ingress.py'].encode('utf-8')
        original_ingress = first_path.read_text()
        first_authority = first.Authority(Event())
        with first_authority.db._read_ctx() as connection:
            connection.execute("UPDATE runtime_epoch SET epoch = 99")
        first.ingress.case_sentinel = True
        first.adapter._active_sessions["case-sentinel"] = object()
        first.posts.append({"case": "sentinel"})
        first.rendered[target] = b"case-specific mutation"
        first_path.write_text("# case-specific mutation")

    with real_case(tmp_path / "second") as second:
        second_authority = second.Authority(Event())
        assert second.ingress is not first_ingress
        assert second.ingress.admit_message.__globals__ is not first_globals
        assert not hasattr(second.ingress, "case_sentinel")
        assert second.adapter._active_sessions == {}
        assert second.posts == []
        assert second.rendered == expected and second.rendered is not first.rendered
        assert Path(second.ingress.__file__) != first_path
        assert Path(second.ingress.__file__).read_text() == original_ingress
        assert second_authority.db is not first_authority.db
        with second_authority.db._read_ctx() as connection:
            assert connection.execute("SELECT epoch FROM runtime_epoch").fetchone() == (9,)

    changed_items = tuple(
        (name, raw + b"\n# source-content cache probe\n" if name == target else raw)
        for name, raw in source_items
    )
    changed_rendered = dict(_rendered_source_template(changed_items))
    assert changed_rendered[target] != expected[target]
    assert b"# source-content cache probe" in changed_rendered[target]


def test_render_template_fault_injection_is_not_cached(monkeypatch):
    source_items = (("probe.py", b"probe"),)
    calls = []

    def fail(_sources):
        calls.append(True)
        raise ValueError("injected renderer failure")

    _rendered_source_template.cache_clear()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(sys.modules[__name__], "render", fail)
            for _ in range(2):
                with pytest.raises(ValueError, match="injected renderer failure"):
                    _rendered_source_template(source_items)
        assert calls == [True, True]
    finally:
        _rendered_source_template.cache_clear()


@pytest.mark.parametrize("waiter", [True, False])
async def test_native_admission_waiter_and_drain_owned_finish_exact_card(
    harness, waiter
):
    await deliver(harness, waiter=waiter)
    assert harness.staged == [True]
    assert len(harness.posts) == 1
    assert harness.posts[0]["event"] == "message.completed"
    assert harness.posts[0]["data"]["answer"] == "complete answer"
    assert harness.native == []
    assert harness.ledger == [
        ("attempt", "ingress-a", "complete answer"),
        ("final", "ingress-a", True),
    ]


async def deliver(harness, *, waiter=False, event=None, timeout=30):
    event = event or Event()
    authority = harness.Authority(event)
    if waiter:
        harness.adapter._message_handler = lambda e: harness.ingress.admit_message(
            authority, e
        )
        async def finish_waiter():
            await harness.adapter._process_message_background(event, "route-key")
            await authority.sessions["authority-session"].task

        try:
            # This is a harness hang guard, not a production latency assertion.
            # Repeated real source compilation can exceed three seconds on CI.
            # One budget covers both adapter completion and its owned drain.
            await asyncio.wait_for(finish_waiter(), timeout)
        finally:
            task = authority.sessions["authority-session"].task
            if task is not None and task is not asyncio.current_task():
                if not task.done():
                    task.cancel()
                # Normal drain exceptions already propagate via finish_waiter;
                # cleanup must preserve an adapter error or cancellation too.
                await asyncio.gather(task, return_exceptions=True)
    else:
        await authority._port_drain(authority.ref)
    return event, authority


def _waiter_delivery_probe(drain, *, adapter_waits=True):
    owners = []

    class Authority:
        def __init__(self, event):
            self.sessions = {"authority-session": SimpleNamespace(task=None)}
            owners.append(self)

    async def background(event, route):
        task = asyncio.create_task(drain())
        owners[-1].sessions["authority-session"].task = task
        if adapter_waits:
            await asyncio.shield(task)

    return SimpleNamespace(
        Authority=Authority, owners=owners,
        adapter=SimpleNamespace(_process_message_background=background),
    )


async def test_waiter_helper_allows_valid_delivery_beyond_old_three_second_budget():
    finished = []

    async def drain():
        await asyncio.sleep(3.05)
        finished.append(True)

    probe = _waiter_delivery_probe(drain)
    try:
        await deliver(probe, waiter=True)
        assert finished == [True]
    finally:
        task = probe.owners[-1].sessions["authority-session"].task
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize("adapter_waits", [True, False])
async def test_waiter_helper_deadline_reclaims_its_unfinished_drain(adapter_waits):
    stopped = []

    async def drain():
        try:
            await asyncio.Event().wait()
        finally:
            stopped.append(True)

    probe = _waiter_delivery_probe(drain, adapter_waits=adapter_waits)
    operation = asyncio.create_task(deliver(probe, waiter=True, timeout=0.02))
    try:
        done, _ = await asyncio.wait({operation}, timeout=5)
        assert done, "waiter helper did not enforce its deadline"
        with pytest.raises(asyncio.TimeoutError):
            await operation
        task = probe.owners[-1].sessions["authority-session"].task
        assert task.done() and task.cancelled()
        assert stopped == [True]
    finally:
        operation.cancel()
        await asyncio.gather(operation, return_exceptions=True)
        task = probe.owners[-1].sessions["authority-session"].task
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


async def test_waiter_helper_preserves_drain_failure_identity():
    failure = RuntimeError("synthetic drain failure")

    async def drain():
        raise failure

    probe = _waiter_delivery_probe(drain, adapter_waits=False)
    with pytest.raises(RuntimeError) as caught:
        await deliver(probe, waiter=True)
    assert caught.value is failure


async def test_waiter_helper_caller_cancellation_reclaims_owned_drain():
    started, stopped = asyncio.Event(), asyncio.Event()

    async def drain():
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    probe = _waiter_delivery_probe(drain)
    operation = asyncio.create_task(deliver(probe, waiter=True))
    try:
        await started.wait()
        operation.cancel()
        with pytest.raises(asyncio.CancelledError):
            await operation
        task = probe.owners[-1].sessions["authority-session"].task
        assert task.done() and task.cancelled() and stopped.is_set()
    finally:
        operation.cancel()
        await asyncio.gather(operation, return_exceptions=True)
        task = probe.owners[-1].sessions["authority-session"].task
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize(
    "harness", [(V0225_FIXTURE, True), (ISSUE471_FIXTURE, True), (V0226_FIXTURE, True)],
    ids=["0225-real-owner", "9b904-real-owner", "0226-real-owner"], indirect=True,
)
@pytest.mark.parametrize("kind", ["sync", "async"])
@pytest.mark.parametrize("change", [
    "none", "first-sender", "profile", "chat", "thread", "superseded", "row-user", "row-generation", "detached-route",
])
async def test_first_card_checks_native_owner_before_policy(
    harness, monkeypatch, kind, change
):
    event = Event(
        source=Source(user_id="current-sender"),
        message_id='["async_delegation","delegation-a",""]',
        internal=True,
    )
    authority = harness.Authority(event)
    live = authority.sessions[authority.ref.session_id]
    live.source = replace(event.source)
    if change == "first-sender":
        live.source.user_id = "first-group-sender"
    elif change in {"profile", "chat", "thread"}:
        setattr(live.source, {"profile": "profile_id", "chat": "chat_id",
                              "thread": "thread_id"}[change], "different")
    elif change == "superseded":
        live.superseded = True
    elif change == "detached-route":
        live.route = "agent:synthetic:detached:old"
        live.source = replace(live.source, chat_id="detached", thread_id="")
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: {
        "ok": True, "disposition": "card", "ttl_ms": 0,
    })
    decisions = []

    async def started(runner, current_event, source):
        if change == "row-user":
            authority.row["payload"]["native_text_v1"]["source"]["user_id"] = "different"
        elif change == "row-generation":
            authority.row["generation"] += 1
        values = {"self": runner, "event": current_event, "source": source,
                  "_quick_key": "route-key", "run_generation": 101}
        config = h.load_runtime_config()
        decision = (h._policy_gate_sync(config, values, "message.started")
                    if kind == "sync" else
                    await harness.real_gate(config, values, "message.started"))
        decisions.append(decision.card)
        if decision.card:
            assert await h.emit_from_hermes_locals_async(values, "message.started")

    harness.before_response = started
    await authority._port_drain(authority.ref)
    accepted = change in {"none", "first-sender"}
    assert decisions == [accepted]
    assert [post["event"] for post in harness.posts] == (
        ["message.started", "message.completed"] if accepted else []
    )
    assert harness.native == ([] if accepted else ["complete answer"])


@pytest.mark.parametrize("harness", [ISSUE471_FIXTURE], ids=["9b904"], indirect=True)
@pytest.mark.parametrize("change", ["route", "profile", "epoch", "row-user", "superseded", "seam"])
@pytest.mark.parametrize("kind", ["sync", "async"])
async def test_first_card_rechecks_owner_after_policy_fetch(harness, monkeypatch, change, kind):
    event = Event()
    authority = harness.Authority(event)
    live = authority.sessions[authority.ref.session_id]
    extractor = harness.adapter._extract_response_content
    entered = threading.Event()
    release = threading.Event()
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)

    def fetch(*args):
        entered.set()
        assert release.wait(3)
        return {"ok": True, "disposition": "card", "ttl_ms": 0}

    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", fetch)
    decisions = []
    changed_evidence = []

    async def started(runner, current_event, source):
        def change_owner():
            if not entered.wait(3):
                return
            if change == "route":
                live.route = "other-route"
            elif change == "profile":
                live.source.profile_id = "other"
            elif change == "epoch":
                authority.epoch += 1
            elif change == "row-user":
                authority.row["payload"]["native_text_v1"]["source"]["user_id"] = "other"
            elif change == "seam":
                harness.adapter._extract_response_content = None
            else:
                live.superseded = True
            changed_evidence.append({
                "route": live.route == "other-route",
                "profile": live.source.profile_id == "other",
                "epoch": authority.epoch == 10,
                "row-user": authority.row["payload"]["native_text_v1"]["source"]["user_id"] == "other",
                "superseded": getattr(live, "superseded", False) is True,
                "seam": harness.adapter._extract_response_content is None,
            })
            release.set()

        owner_change_thread = threading.Thread(target=change_owner, daemon=True)
        owner_change_thread.start()
        values = {"self": runner, "event": current_event, "source": source,
                  "_quick_key": "route-key", "run_generation": 101}
        config = h.load_runtime_config()
        try:
            decision = (h._policy_gate_sync(config, values, "message.started")
                        if kind == "sync" else
                        await harness.real_gate(config, values, "message.started"))
            decisions.append(decision.card)
        finally:
            release.set()
            owner_change_thread.join(3)
            harness.adapter._extract_response_content = extractor
        assert not owner_change_thread.is_alive()

    harness.before_response = started
    await authority._port_drain(authority.ref)
    assert decisions == [False]
    assert len(changed_evidence) == 1
    assert changed_evidence[0][change] is True
    assert sum(changed_evidence[0].values()) == 1
    assert harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize("harness", [ISSUE471_FIXTURE], ids=["9b904"], indirect=True)
@pytest.mark.parametrize("context", ["child-task", "worker-thread"])
@pytest.mark.parametrize("first_event", ["message.started", "system.notice", "interaction.requested"])
async def test_unpinned_admission_without_original_frame_keeps_native(
    harness, monkeypatch, context, first_event
):
    event = Event()
    authority = harness.Authority(event)
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    queries = []
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: queries.append(a))
    decisions = []

    async def started(runner, current_event, source):
        values = {"self": runner, "event": current_event, "source": source,
                  "_quick_key": "route-key", "run_generation": 101}
        config = h.load_runtime_config()
        if context == "child-task":
            result = await asyncio.create_task(harness.real_gate(config, values, first_event))
        else:
            result = await asyncio.to_thread(h._policy_gate_sync, config, values, first_event)
        decisions.append(result.card)

    harness.before_response = started
    await authority._port_drain(authority.ref)
    assert decisions == [False]
    assert queries == [] and harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize("harness", [ISSUE471_FIXTURE], ids=["9b904"], indirect=True)
async def test_first_card_rejects_a_changed_durable_row_between_reads(harness, monkeypatch):
    from copy import deepcopy

    event = Event(
        source=Source(user_id="current-sender"),
        message_id='["async_delegation","delegation-a",""]', internal=True,
    )
    authority = harness.Authority(event)
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    calls = []
    decisions = []
    queries = []
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: queries.append(a))

    async def started(runner, current_event, source):
        state = sys.modules["hermes_state_runtime"]

        def read_row(db, **kwargs):
            calls.append(kwargs["admission_id"])
            row = deepcopy(authority.row)
            if len(calls) >= 2:
                row["payload"]["native_text_v1"]["source"]["user_id"] = "different"
            return row

        monkeypatch.setattr(state, "get_session_admission", read_row)
        values = {"self": runner, "event": current_event, "source": source,
                  "_quick_key": "route-key", "run_generation": 101}
        decisions.append((await harness.real_gate(
            h.load_runtime_config(), values, "message.started"
        )).card)

    harness.before_response = started
    await authority._port_drain(authority.ref)
    assert len(calls) >= 2 and decisions == [False]
    assert queries == [] and harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize(
    "harness", [(FIXTURE, True), (NEW_FIXTURE, True)],
    ids=["5fc-real-owner", "0224-real-owner"], indirect=True,
)
@pytest.mark.parametrize("kind", ["sync", "async"])
async def test_prior_cohorts_accept_valid_first_card_with_original_owner(
    harness, monkeypatch, kind
):
    event = Event()
    authority = harness.Authority(event)
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: {
        "ok": True, "disposition": "card", "ttl_ms": 0,
    })
    decisions = []

    async def started(runner, current_event, source):
        values = {"self": runner, "event": current_event, "source": source,
                  "_quick_key": "route-key", "run_generation": 101}
        config = h.load_runtime_config()
        decision = (h._policy_gate_sync(config, values, "message.started")
                    if kind == "sync" else
                    await harness.real_gate(config, values, "message.started"))
        decisions.append(decision.card)

    harness.before_response = started
    await authority._port_drain(authority.ref)
    assert decisions == [True]
    assert [post["event"] for post in harness.posts] == ["message.completed"]
    assert harness.native == []


@pytest.mark.parametrize("harness", [ISSUE471_FIXTURE], ids=["9b904"], indirect=True)
@pytest.mark.parametrize("first_event", ["system.notice", "interaction.requested"])
@pytest.mark.parametrize("kind", ["sync", "async"])
async def test_invalid_owner_cannot_pin_notice_or_interaction_first(
    harness, monkeypatch, first_event, kind
):
    event = Event()
    authority = harness.Authority(event)
    authority.sessions[authority.ref.session_id].source = replace(
        event.source, profile_id="different"
    )
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    queries = []
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: queries.append(a))
    decisions = []

    async def started(runner, current_event, source):
        values = {"self": runner, "event": current_event, "source": source,
                  "_quick_key": "route-key", "run_generation": 101}
        config = h.load_runtime_config()
        decision = (h._policy_gate_sync(config, values, first_event) if kind == "sync"
                    else await harness.real_gate(config, values, first_event))
        decisions.append(decision.card)

    harness.before_response = started
    await authority._port_drain(authority.ref)
    assert decisions == [False]
    assert queries == [] and harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize(
    "harness,internal,use_real_gate",
    [
        ((V0225_FIXTURE, True), False, True),
        ((V0225_FIXTURE, True), True, True),
        (ISSUE471_FIXTURE, False, True),
        (ISSUE471_FIXTURE, True, True),
    ],
    indirect=["harness"],
    ids=["0225-normal", "0225-internal", "9b904-normal", "9b904-internal"],
)
async def test_rendered_start_hook_accepts_its_source_copy_before_completion(
    harness, monkeypatch, internal, use_real_gate
):
    event = Event(
        source=Source(user_id="current-sender"),
        message_id='["async_delegation","delegation-a",""]' if internal else "ingress-a",
        internal=internal,
    )
    authority = harness.Authority(event)
    source_tree = ast.parse(harness.rendered["gateway/run_turn.py"])
    method = next(node for node in ast.walk(source_tree)
                  if isinstance(node, ast.AsyncFunctionDef)
                  and node.name == "_handle_message_with_agent")
    hook = next(node for node in method.body if isinstance(node, ast.Try))
    hook_function = ast.FunctionDef(
        name="run_start", args=method.args, body=[hook], decorator_list=[], returns=None,
        type_comment=None,
    )
    namespace = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[hook_function], type_ignores=[])),
                 "rendered-9b904-start", "exec"), namespace)
    if use_real_gate:
        monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    monkeypatch.setattr(h, "_hfc_eager_ensure_command_card_hooks", lambda *a: None)
    hook_sources = []

    def handle_command(local_vars):
        hook_sources.append(local_vars["source"])
        return False

    monkeypatch.setattr(h, "handle_hfc_command_from_hermes_locals", handle_command)
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: {
        "ok": True, "disposition": "card", "ttl_ms": 0,
    })
    first_sent = asyncio.Event()

    async def post(url, payload, timeout):
        harness.posts.append(payload)
        if payload["event"] == "message.started":
            first_sent.set()
        return successful_post_receipt(payload)

    monkeypatch.setattr(h, "_post_json_response", post)
    monkeypatch.setattr(h, "_post_json", post)

    async def started(runner, current_event, source):
        assert source.message_id is None
        namespace["run_start"](runner, current_event, source, "route-key", 101)
        await asyncio.wait_for(first_sent.wait(), 3)
        assert source.message_id is None  # the rendered hook modified its copy only
        assert current_event.source.message_id is None
        assert hook_sources[-1].message_id == current_event.message_id
        assert hook_sources[-1]._hfc_turn_id == current_event.message_id
        return hook_sources[-1]

    harness.before_response = started
    await authority._port_drain(authority.ref)
    assert [post["event"] for post in harness.posts] == ["message.started", "message.completed"]
    assert harness.native == []


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
async def test_internal_source_user_id_completes_one_card_at_original_base_seam(harness):
    event = Event(source=Source(user_id="a1b2c3d4"))
    await deliver(harness, event=event)

    assert harness.staged == [True]
    assert len(harness.posts) == 1
    assert harness.posts[0]["data"]["admission_user_id"] == "a1b2c3d4"
    assert "sender_open_id" not in harness.posts[0]["data"]
    assert harness.native == []


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
async def test_automation_admission_delivers_only_its_card(harness):
    # producer_identity() serializes the upstream tuple as JSON before the
    # native envelope is persisted; execute_admission does not stamp internal
    # events with _claimed_owner.
    event = Event(
        source=Source(user_id="a1b2c3d4"),
        message_id='["async_delegation","delegation-a",""]',
        internal=True,
    )
    await deliver(harness, event=event)

    assert harness.staged == [True]
    assert len(harness.posts) == 1
    assert harness.posts[0]["event"] == "message.completed"
    assert harness.native == []


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
async def test_automation_source_anchor_drift_cannot_reuse_old_reply(harness):
    event = Event(
        source=Source(user_id="a1b2c3d4", message_id="om_old"),
        message_id='["async_delegation","delegation-a",""]',
        internal=True,
    )
    harness.rebuild_source = True
    harness.mutate_source = lambda source: setattr(source, "message_id", None)
    await deliver(harness, event=event)
    assert harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
@pytest.mark.parametrize(
    "changed", ["principal", "target", "owner", "request", "identity", "route", "user", "thread"]
)
async def test_automation_claim_drift_cannot_suppress_native(harness, changed):
    event = Event(
        source=Source(user_id="a1b2c3d4"),
        message_id='["async_delegation","delegation-a",""]',
        internal=True,
    )
    authority = harness.Authority(event)
    row = authority.row
    envelope = row["payload"]["native_text_v1"]
    if changed == "principal":
        row["principal_id"] = "messaging:other"
    elif changed == "target":
        row["target_session_id"] = "other"
    elif changed == "owner":
        envelope["automation"]["owner"] = "other"
    elif changed == "request":
        row["request_id"] = "other"
    elif changed == "identity":
        envelope["automation"]["identity"] = "other"
    elif changed == "route":
        envelope["route"] = "other"
    else:
        envelope["source"]["user_id" if changed == "user" else "thread_id"] = "other"

    await authority._port_drain(authority.ref)

    assert harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
@pytest.mark.parametrize("changed", ["row", "owner"])
async def test_internal_claimed_owner_cannot_bypass_automation_proof(harness, changed):
    event = Event(
        source=Source(user_id="a1b2c3d4"),
        message_id='["async_delegation","delegation-a",""]',
        internal=True,
    )
    authority = harness.Authority(event)
    if changed == "row":
        authority.row["principal_id"] = "messaging:other"
    restore = harness.ingress.restore_native

    def restored(*args):
        value = restore(*args)
        value._claimed_owner = (
            ("other", 7) if changed == "owner" else (authority.ref.session_id, 7)
        )
        return value

    harness.ingress.restore_native = restored
    await authority._port_drain(authority.ref)
    assert harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
@pytest.mark.parametrize("field", ["user_id", "profile_id", "thread_id"])
async def test_internal_admission_identity_drift_keeps_native(harness, field):
    event = Event(source=Source(user_id="a1b2c3d4"))
    harness.rebuild_source = True
    harness.mutate_source = lambda source: setattr(source, field, "other")

    await deliver(harness, event=event)

    assert harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
@pytest.mark.parametrize("first_event", ["message.started", "system.notice"])
async def test_empty_source_user_id_keeps_native_before_card_policy(
    harness, monkeypatch, first_event
):
    event = Event(source=Source(user_id=""))
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)

    async def started(runner, event, source):
        assert not await h.emit_from_hermes_locals_async(
            {
                "self": runner,
                "event": event,
                "source": source,
                "content": "system notice",
            },
            first_event,
        )

    harness.before_response = started
    await deliver(harness, event=event)

    assert harness.posts == []
    assert harness.staged == [False]
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize("waiter", [True, False])
async def test_reconstructed_source_keeps_full_admission_identity(harness, waiter):
    harness.rebuild_source = True
    await deliver(harness, waiter=waiter)
    assert harness.staged == [True]
    assert len(harness.posts) == 1
    assert harness.native == []


@pytest.mark.parametrize("field", ["chat_id", "thread_id", "user_id", "profile_id", "chat_type"])
async def test_reconstructed_source_field_change_cannot_claim_completion(harness, field):
    harness.rebuild_source = True
    harness.mutate_source = lambda source: setattr(source, field, "different")
    await deliver(harness)
    assert harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize("failure", ["source", "loaded", "seam"])
async def test_unknown_admission_is_native_before_first_card_event(harness, monkeypatch, failure):
    if failure == "source":
        Path(harness.ingress.__file__).write_text("# unsupported source")
    elif failure == "loaded":
        # A helper drift leaves execution usable but must fail the loaded gate.
        harness.ingress.deliver_settled = noop
    else:
        harness.adapter._extract_response_content = noop
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    queries = []
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: queries.append(a))

    async def started(runner, event, source):
        assert not await h.emit_from_hermes_locals_async(
            {"self": runner, "event": event, "source": source}, "message.started"
        )
    harness.before_response = started
    if failure in {"loaded", "seam"}:
        # Verify the pre-admission decision without executing the deliberately
        # broken delivery/extractor port afterwards.
        async def stop(runner, event, source):
            await started(runner, event, source)
            raise asyncio.CancelledError
        harness.before_response = stop
        with pytest.raises(asyncio.CancelledError):
            await deliver(harness)
    else:
        await deliver(harness)
        assert harness.native == ["complete answer"]
    assert harness.posts == [] and queries == []


@pytest.mark.parametrize("first_event", ["system.notice", "interaction.requested"])
async def test_unknown_admission_notice_or_interaction_cannot_pin_card_first(
    harness, monkeypatch, first_event
):
    Path(harness.ingress.__file__).write_text("# unsupported source")
    monkeypatch.setattr(h, "_policy_gate_async", harness.real_gate)
    queries = []
    monkeypatch.setattr(h, "_fetch_delivery_policy_sync", lambda *a: queries.append(a))
    async def before(runner, event, source):
        values = {"self": runner, "event": event, "source": source}
        config = h.load_runtime_config()
        assert not (await harness.real_gate(config, values, first_event)).card
        assert not await h.emit_from_hermes_locals_async(values, "message.started")
    harness.before_response = before
    await deliver(harness)
    assert harness.posts == [] and queries == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize("waiter", [True, False])
@pytest.mark.parametrize("kind", ["media", "images", "files"])
async def test_native_actual_extraction_attachment_only_completes_without_text_ack(
    harness, waiter, kind
):
    setattr(harness, kind, ["/tmp/fixture.png"])
    await deliver(harness, waiter=waiter)
    assert len(harness.posts) == 1
    assert harness.posts[0]["data"]["answer"] == ""
    assert harness.posts[0]["data"]["native_delivery"] == "required"
    assert "obligation_key" not in harness.posts[0]["data"]["native_handoff"]
    assert harness.native == []
    assert harness.attachments


@pytest.mark.parametrize("waiter", [True, False])
async def test_sidecar_post_failure_preserves_complete_native_and_ledger(
    harness, monkeypatch, waiter
):
    async def failed(*a, **k):
        raise OSError("loopback transport failed")

    monkeypatch.setattr(h, "_post_json_response", failed)
    await deliver(harness, waiter=waiter)
    assert harness.native == ["complete answer"]
    assert harness.ledger[-1] == ("final", "ingress-a", True)


@pytest.mark.parametrize("failure", ["transport", "not-applied"])
async def test_admission_ack_break_emits_one_fixed_category(harness, monkeypatch, failure):
    warnings = []
    monkeypatch.setattr(
        diagnostics, "_emit", lambda message, **_kwargs: warnings.append(message)
    )
    monkeypatch.setattr(h, "_recover_exact_terminal_native_handoff", noop)

    async def post(*args, **kwargs):
        if failure == "transport":
            raise OSError("synthetic transport failure")
        return {"ok": True, "applied": False}

    monkeypatch.setattr(h, "_post_json_response", post)
    await deliver(harness)

    assert harness.native == ["complete answer"]
    expected = "ack-transport-error" if failure == "transport" else "ack-not-applied"
    assert f"admission completion attempt: {expected}" in warnings
    assert sum("admission completion attempt:" in warning for warning in warnings) == 1
    assert "complete answer" not in "\n".join(warnings)


@pytest.mark.parametrize("downgrade", ["not-capable", "not-exact-scope"])
async def test_ack_normal_downgrade_does_not_mask_transport_failure(
    harness, monkeypatch, downgrade
):
    warnings: list[str] = []
    monkeypatch.setattr(
        diagnostics, "_emit", lambda message, **_kwargs: warnings.append(message)
    )
    monkeypatch.setattr(h, "_recover_exact_terminal_native_handoff", noop)
    if downgrade == "not-capable":
        monkeypatch.setattr(h, "_exact_stage_allows_ack", lambda _: False)
    else:
        monkeypatch.setattr(h, "is_exact_native_text_scope", lambda _: False)

    async def failed(*args, **kwargs):
        raise OSError("synthetic transport failure")

    monkeypatch.setattr(h, "_post_json_response", failed)
    await deliver(harness)

    assert harness.native == ["complete answer"]
    assert warnings == ["admission completion attempt: ack-transport-error"]


@pytest.mark.parametrize("downgrade", ["not-capable", "not-exact-scope"])
async def test_ack_normal_downgrade_is_debug_and_still_suppresses_native(
    harness, monkeypatch, downgrade
):
    emitted = []
    monkeypatch.setattr(
        diagnostics,
        "_emit",
        lambda message, *, debug=False: emitted.append((message, debug)),
    )
    if downgrade == "not-capable":
        monkeypatch.setattr(h, "_exact_stage_allows_ack", lambda _: False)
    else:
        monkeypatch.setattr(h, "is_exact_native_text_scope", lambda _: False)

    await deliver(harness)

    assert harness.native == []
    expected = "ack-not-capable" if downgrade == "not-capable" else "ack-not-exact-scope"
    assert emitted == [(f"admission completion attempt: {expected}", True)]


@pytest.mark.parametrize(
    "change", ["bot", "sender", "thread", "profile", "chat", "ttl", "source"]
)
async def test_changed_handoff_identity_or_expiry_never_suppresses_native(
    harness, change, monkeypatch
):
    from hermes_feishu_card import admission_completion as ac

    if change == "bot":
        harness.before_extract = lambda: setattr(
            harness.adapter, "_app_id", "other-app"
        )
    elif change == "ttl":
        harness.before_extract = lambda: monkeypatch.setattr(
            ac, "monotonic", lambda: 10**15
        )
    elif change == "source":
        harness.before_extract = lambda: Path(harness.ingress.__file__).write_text(
            "# drift"
        )
    else:
        original = ac.consume_extracted

        def consume(values, profile):
            event = values["event"]
            attribute = {
                "sender": "user_id",
                "thread": "thread_id",
                "profile": "profile_id",
                "chat": "chat_id",
            }[change]
            setattr(event.source, attribute, "other")
            return original(values, profile)

        monkeypatch.setattr(ac, "consume_extracted", consume)
    await deliver(harness)
    assert harness.posts == []
    assert harness.native == ["complete answer"]


async def test_attachment_failure_cleans_carrier_and_next_turn_is_not_starved(harness):
    harness.media = ["/tmp/fixture.png"]
    harness.fail_attachments = True
    await deliver(harness)
    assert harness.posts == []
    assert h._exact_completion_stage_for_current_task() is None
    harness.media = []
    harness.fail_attachments = False
    await deliver(harness, event=Event(message_id="ingress-b"))
    assert len(harness.posts) == 1 and harness.posts[0]["turn_id"] == "ingress-b"
    assert harness.native == []


async def test_duplicate_and_late_original_delivery_do_not_replay_card(harness):
    _, authority = await deliver(harness)
    await harness.ingress.deliver_settled(authority, authority.row["admission_id"])
    assert len(harness.posts) == 1
    assert h._exact_completion_stage_for_current_task() is None


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
async def test_internal_identity_duplicate_and_late_completion_do_not_replay(harness):
    event = Event(source=Source(user_id="a1b2c3d4"))
    _, authority = await deliver(harness, event=event)

    await harness.ingress.deliver_settled(authority, authority.row["admission_id"])

    assert len(harness.posts) == 1
    assert harness.native == []
    assert h._exact_completion_stage_for_current_task() is None


async def test_two_turns_and_cancelled_turn_do_not_reuse_previous_completion(harness):
    await deliver(harness)
    async def cancel(*args):
        raise asyncio.CancelledError
    harness.before_response = cancel
    with pytest.raises(asyncio.CancelledError):
        await deliver(harness, event=Event(message_id="ingress-cancelled"))
    harness.before_response = noop
    harness.body = "next answer"
    await deliver(harness, waiter=True, event=Event(message_id="ingress-next"))
    assert [(p["turn_id"], p["data"]["answer"]) for p in harness.posts] == [
        ("ingress-a", "complete answer"), ("ingress-next", "next answer")
    ]
    assert harness.native == []


@pytest.mark.parametrize("waiter", [True, False])
async def test_candidate_multi_api_and_synthetic_tool_events_finish_once(harness, waiter):
    """A candidate scenario; does not reproduce the reporter's real tool failure."""
    harness.api_calls = 3
    async def tools(runner, event, source):
        for phase in ("running", "completed"):
            assert await h.emit_from_hermes_locals_async({
                "self": runner, "event": event, "source": source,
                "tool_name": "synthetic_tool", "tool_call_id": "synthetic-call",
                "tool_status": phase,
            }, "tool.updated")
    harness.before_response = tools
    await deliver(harness, waiter=waiter)
    assert [p["event"] for p in harness.posts] == [
        "tool.updated", "tool.updated", "message.completed"
    ]
    assert harness.native == []
    assert harness.staged == [True]


@pytest.mark.parametrize("api_calls", [4, 5])
@pytest.mark.parametrize("waiter", [True, False])
async def test_multi_api_footer_completion_stays_one_card(harness, waiter, api_calls):
    """The real v0.22.4 footer is appended before terminal staging."""
    harness.api_calls = api_calls
    harness.footer = "⏱️ 54s · synthetic footer"

    async def tools(runner, event, source):
        for phase in ("running", "completed"):
            assert await h.emit_from_hermes_locals_async({
                "self": runner,
                "event": event,
                "source": source,
                "tool_name": "synthetic_tool",
                "tool_call_id": "synthetic-call",
                "tool_status": phase,
            }, "tool.updated")

    harness.before_response = tools
    await deliver(harness, waiter=waiter)
    assert [p["event"] for p in harness.posts] == [
        "tool.updated", "tool.updated", "message.completed"
    ]
    assert harness.posts[-1]["data"]["answer"] == (
        "complete answer\n\n⏱️ 54s · synthetic footer"
    )
    assert harness.native == []
    assert harness.staged == [True]


def test_mixed_known_source_files_are_not_a_supported_cohort(harness):
    from hermes_feishu_card import admission_completion as ac
    current = Path(sys.modules["gateway.session_authority"].__file__)
    # Choose the opposite source family using the current file's digest.
    old = hashlib.sha256(current.read_bytes()).hexdigest() == ac.SOURCE_HASHES["gateway.session_authority"]
    files = load_sources(NEW_FIXTURE if old else FIXTURE)
    current.write_text(files["gateway/session_authority.py"])
    assert ac._verified() is None
    assert ac.unsupported_reason() == "unsupported-source"


@pytest.mark.parametrize(
    "module,function",
    [
        ("gateway.session_ingress", "deliver_settled"),
        ("gateway.session_ingress", "execute_admission"),
        ("gateway.session_authority", "_drain"),
    ],
)
def test_same_file_loaded_topology_drift_is_rejected(harness, module, function):
    from hermes_feishu_card import admission_completion as ac

    assert ac._verified() is not None
    owner = sys.modules[module]
    if module.endswith("authority"):
        owner = owner.SessionAuthority
    original = getattr(owner, function)

    async def replacement(*a, **k):
        return None

    setattr(owner, function, replacement)
    try:
        assert ac._verified() is None
    finally:
        setattr(owner, function, original)


@pytest.mark.parametrize(
    "fixture", [FIXTURE, NEW_FIXTURE, V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["5fc", "0224", "0225", "9b904"]
)
def test_full_official_family_idempotence_and_original_bytes_restore(fixture):
    from hermes_feishu_card.install import patcher

    files = load_sources(fixture)
    raw = files["gateway/platforms/base.py"]
    patched = patcher.apply_base_patch(raw)
    assert patched.count("capture_admission_base_extraction(locals())") == 1
    assert patcher.apply_base_patch(patched) == patched
    assert patcher.remove_base_patch(patched) == raw
    assert patcher.remove_base_patch_lenient(patched) == raw
    drift = raw.replace(
        'force_document = "[[as_document]]" in response', "force_document = False"
    )
    assert (
        "capture_admission_base_extraction(locals())"
        not in patcher.apply_base_patch(drift)
    )
    if fixture == ISSUE471_FIXTURE:
        from hermes_feishu_card.install.decomposed_ownership import _remove_target
        from hermes_feishu_card.install.source_layout import DECOMPOSED_SOURCE_TARGETS

        originals = {name: files[name].encode() for name in DECOMPOSED_SOURCE_TARGETS
                     if name in files}
        patched_sources = render(originals)
        assert render(originals) == patched_sources
        assert {name: _remove_target(name, raw) for name, raw in patched_sources.items()} == originals


async def test_real_busy_observer_copies_carrier_with_original_marker_move(harness):
    event = Event()
    authority = harness.Authority(event)
    harness.adapter._background_tasks = set()
    harness.adapter._message_handler = lambda e: harness.ingress.admit_message(
        authority, e
    )
    await asyncio.wait_for(
        harness.ingress.dispatch_shared_busy(harness.adapter, event, "route-key"), 4
    )
    tasks = list(harness.adapter._background_tasks)
    if tasks:
        await asyncio.gather(*tasks)
    await authority.sessions["authority-session"].task
    assert len(harness.posts) == 1
    assert harness.native == []
    assert harness.ledger[-1] == ("final", "ingress-a", True)


async def test_real_late_waiter_registration_moves_held_carrier_to_adopter(harness):
    original = Event()
    adopter = Event()
    authority = harness.Authority(original)

    def register():
        authority.native_waiters.add(authority.row["admission_id"])
        authority.marker_adopters = {authority.row["admission_id"]: adopter}
        authority.waiters[authority.row["admission_id"]] = (
            asyncio.get_running_loop().create_future()
        )

    harness.before_deliver = register
    await authority._port_drain(authority.ref)
    assert harness.posts == []
    assert authority.pending_deliveries == {}
    await harness.ingress.deliver_response(
        harness.adapter, adopter, "route-key", "complete answer"
    )
    assert len(harness.posts) == 1 and harness.native == []


@pytest.mark.parametrize("change", ["drop-hook", "same-token"])
async def test_loaded_extractor_drift_with_valid_source_never_uses_direct_suppression(
    harness, change
):
    original = harness.adapter._extract_response_content

    async def altered(self, *a, **k):
        if change == "same-token":
            capture_admission_base_extraction = None
            assert capture_admission_base_extraction is None
        return await original(*a, **k)

    from types import MethodType

    harness.adapter._extract_response_content = MethodType(altered, harness.adapter)
    await deliver(harness)
    assert harness.posts == []
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize("failed", [True, False])
async def test_extractor_exception_never_leaves_previous_stage_for_next_admission(
    harness, failed
):
    if failed:

        def error():
            raise RuntimeError("extractor failed")

        harness.before_extract = error
        await deliver(harness)
        assert harness.posts == [] and harness.native == []
        assert h._exact_completion_stage_for_current_task() is None
        harness.before_extract = lambda: None
    await deliver(harness, event=Event(message_id="ingress-next"))
    assert len(harness.posts) == 1
    assert harness.posts[0]["turn_id"] == "ingress-next"


async def test_real_base_tts_caption_skips_text_and_still_finishes_card(harness):
    harness.tts = True
    await deliver(harness, waiter=True)
    assert harness.tts_calls == ["complete answer"]
    assert len(harness.posts) == 1
    assert "obligation_key" not in harness.posts[0]["data"]["native_handoff"]
    assert harness.native == []
    assert h._exact_completion_stage_for_current_task() is None


@pytest.mark.parametrize("waiter", [True, False])
@pytest.mark.parametrize(
    "response",
    [{"ok": True, "applied": True}, {"ok": True}, {"ok": False, "applied": False}],
)
async def test_carrier_final_crosses_real_loopback_http_without_broadening_ack(
    harness, monkeypatch, waiter, response
):
    from aiohttp import web

    seen = []

    async def endpoint(request):
        seen.append(await request.json())
        return web.json_response(response)

    app = web.Application()
    app.router.add_post("/events", endpoint)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        monkeypatch.setattr(
            h,
            "load_runtime_config",
            lambda: SimpleNamespace(
                enabled=True,
                event_url=f"http://127.0.0.1:{port}/events",
                timeout_seconds=5,
            ),
        )
        monkeypatch.setattr(h, "_post_json_response", harness.real_post)
        # This checks ACK semantics, not a three-second latency contract.
        # Source verification and real loopback run concurrently with CI shards;
        # retain a finite deadlock guard without cancelling a valid delivery.
        await deliver(harness, waiter=waiter, timeout=30)
        assert len(seen) == 1
        assert seen[0]["data"]["answer"] == "complete answer"
        assert seen[0]["data"]["native_handoff"]["obligation_key"]
        assert harness.native == (
            [] if response.get("applied") is True else ["complete answer"]
        )
        assert harness.ledger[-1] == ("final", "ingress-a", True)
    finally:
        await runner.cleanup()


@pytest.mark.parametrize("waiter", [True, False])
async def test_real_sidecar_events_handler_terminalizes_existing_owner(
    harness, monkeypatch, tmp_path, waiter
):
    from aiohttp.test_utils import TestServer, TestClient
    from hermes_feishu_card.server import create_app, SESSIONS_KEY
    from hermes_feishu_card.native_handoff import NativeHandoffStore

    class FeishuPort:
        async def send_card(self, *a, **k):
            return "om_owned-card"

        async def update_card_message(self, *a, **k):
            pass

        async def send_text_message(self, *a, **k):
            raise AssertionError("unexpected sidecar text")

    app = create_app(
        FeishuPort(),
        native_handoff_store=NativeHandoffStore(tmp_path / "handoff"),
        operations_transport_root_secret=b"x" * 32,
    )
    client = TestClient(TestServer(app, host="127.0.0.1"))
    await client.start_server()
    try:
        url = str(client.make_url("/events"))
        monkeypatch.setattr(
            h,
            "load_runtime_config",
            lambda: SimpleNamespace(enabled=True, event_url=url, timeout_seconds=5),
        )
        monkeypatch.setattr(h, "_post_json_response", harness.real_post)
        event = Event()
        started = h.build_event(
            "message.started",
            {
                "event": event,
                "source": event.source,
                "message_id": event.message_id,
                "answer": "",
            },
        )
        response = await client.post("/events", json=started)
        assert response.status == 200 and (await response.json())["applied"] is True
        await deliver(harness, waiter=waiter, event=event, timeout=30)
        sessions = list(app[SESSIONS_KEY].values())
        assert len(sessions) == 1
        assert sessions[0].status == "completed"
        assert sessions[0].answer_text == "complete answer"
        assert harness.native == []
    finally:
        await client.close()


@pytest.mark.parametrize("waiter", [True, False])
async def test_real_sidecar_authenticated_admission_rejection_keeps_native(
    harness, monkeypatch, tmp_path, waiter
):
    from aiohttp.test_utils import TestServer, TestClient
    from hermes_feishu_card.server import create_app, SESSIONS_KEY
    from hermes_feishu_card.native_handoff import NativeHandoffStore

    class NoFeishuExpected:
        async def send_card(self, *a, **k):
            raise AssertionError("unauthenticated event created card")

    app = create_app(
        NoFeishuExpected(),
        native_handoff_store=NativeHandoffStore(tmp_path / "handoff"),
        operations_transport_root_secret=b"x" * 32,
        event_auth_required=True,
    )
    client = TestClient(TestServer(app, host="127.0.0.1"))
    await client.start_server()
    try:
        url = str(client.make_url("/events"))
        monkeypatch.setattr(
            h,
            "load_runtime_config",
            lambda: SimpleNamespace(enabled=True, event_url=url, timeout_seconds=5),
        )
        monkeypatch.setattr(h, "_post_json_response", harness.real_post)
        await deliver(harness, waiter=waiter, timeout=30)
        assert not app[SESSIONS_KEY]
        assert harness.native == ["complete answer"]
        assert harness.ledger[-1] == ("final", "ingress-a", True)
    finally:
        await client.close()


async def test_owner_changes_during_terminal_http_ack_preserve_native(
    harness, monkeypatch
):
    async def post(*a, **k):
        harness.adapter._app_id = "new-app"
        return {"ok": True, "applied": True}

    monkeypatch.setattr(h, "_post_json_response", post)
    await deliver(harness)
    assert harness.native == ["complete answer"]
    assert harness.ledger[-1] == ("final", "ingress-a", True)


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
async def test_applied_terminal_ack_only_suppresses_its_original_native_send(
    harness, monkeypatch
):
    from hermes_feishu_card import admission_completion as ac

    current = {"value": True}
    original = ac._authority_current

    def authority(offer, *, started, require_current=True):
        return original(offer, started=started) and (
            current["value"] or not require_current
        )

    async def post(url, payload, timeout):
        harness.posts.append(payload)
        current["value"] = False
        return {"ok": True, "applied": True}

    monkeypatch.setattr(ac, "_authority_current", authority)
    monkeypatch.setattr(h, "_post_json_response", post)
    await deliver(harness)

    assert len(harness.posts) == 1
    assert harness.native == []
    assert harness.ledger[-1] == ("final", "ingress-a", True)


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
@pytest.mark.parametrize("change", ["stage", "payload", "event", "generation", "adapter"])
async def test_applied_ack_cannot_claim_replaced_request_or_identity(harness, monkeypatch, change):
    calls = []

    async def post(url, payload, timeout):
        calls.append("entered")
        stage = h._HFC_EXACT_COMPLETION_STAGE.get()
        assert stage is not None
        if change == "stage":
            stage["payload"]["data"]["answer"] = "changed"
        elif change == "payload":
            payload["data"]["answer"] = "changed"
        elif change == "event":
            stage["_admission_event"].message_id = "other"
        elif change == "generation":
            stage["_admission_claim"].runtime_generation += 1
        else:
            harness.adapter._app_id = "other"
        calls.append("applied")
        return {"ok": True, "applied": True}

    monkeypatch.setattr(h, "_post_json_response", post)
    await deliver(harness)

    assert calls == ["entered", "applied"]
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
async def test_http_child_context_replacement_does_not_change_parent_stage(harness, monkeypatch):
    calls = []

    async def post(url, payload, timeout):
        calls.append("entered")

        async def child():
            calls.append("child-entered")
            stage = h._HFC_EXACT_COMPLETION_STAGE.get()
            assert stage is not None
            h._HFC_EXACT_COMPLETION_STAGE.set(dict(stage))
            harness.posts.append(payload)
            calls.append("applied")
            return {"ok": True, "applied": True}

        return await asyncio.create_task(child())

    monkeypatch.setattr(h, "_post_json_response", post)
    await deliver(harness)

    assert calls == ["entered", "child-entered", "applied"]
    assert [post["event"] for post in harness.posts] == ["message.completed"]
    assert harness.native == []


@pytest.mark.parametrize(
    "harness", [V0225_FIXTURE, ISSUE471_FIXTURE],
    ids=["0225", "9b904"], indirect=True,
)
async def test_parent_context_stage_replacement_cannot_consume_old_ack(harness, monkeypatch):
    original = h._post_admission_terminal
    calls = []

    async def replace_parent_stage(*args):
        calls.append("entered")
        result, attempt = await original(*args)
        stage = h._HFC_EXACT_COMPLETION_STAGE.get()
        assert stage is args[0]
        assert result == {"ok": True, "applied": True}
        assert attempt is not None
        h._HFC_EXACT_COMPLETION_STAGE.set(dict(stage))
        calls.append("replaced")
        return result, attempt

    monkeypatch.setattr(h, "_post_admission_terminal", replace_parent_stage)
    await deliver(harness)

    assert calls == ["entered", "replaced"]
    assert [post["event"] for post in harness.posts] == ["message.completed"]
    assert harness.native == ["complete answer"]


@pytest.mark.parametrize("waiter", [True, False])
@pytest.mark.parametrize("api_calls", [0, 1, 3])
@pytest.mark.parametrize("post_failure", [False, True])
async def test_observed_legacy_rate_survives_authority_handoff_and_ack_failure(
    harness, monkeypatch, waiter, api_calls, post_failure
):
    """Combine observer consumption with actual rendered cross-Task delivery.

    The native DB/model ports remain fake; the plugin cache, admission/waiter,
    extraction and Base ledger entrypoints are real. No plugin events are sent.
    """
    from hermes_feishu_card.hermes_plugin_runtime import PluginRuntime

    plugin_posts = []
    runtime = PluginRuntime(post=lambda *args: plugin_posts.append(args), observe_only=True)
    monkeypatch.setattr(h, "_plugin_runtime", lambda: runtime)
    harness.api_calls = api_calls
    observed = dict(
        session_id="physical-session", turn_id="observed-turn", platform="feishu",
        api_request_id="observed-request", model="synthetic-model",
        provider="synthetic-provider", usage={"input_tokens": 10, "output_tokens": 80},
        api_duration=2.0,
    )
    runtime.handle_pre_llm_call(**observed)
    runtime.handle_post_api_request(**observed)
    takes = []
    original_take = runtime.take_observed_rate

    def take(session_id, turn_id):
        takes.append((session_id, turn_id))
        return original_take(session_id, turn_id)

    monkeypatch.setattr(runtime, "take_observed_rate", take)
    original_build = h.build_event
    previews = []

    def build(name, values, **kwargs):
        if name == "message.completed" and not kwargs.get("preview"):
            previews.append(original_build(name, values, preview=True))
            assert takes == []
        return original_build(name, values, **kwargs)

    monkeypatch.setattr(h, "build_event", build)
    attempts = []
    requests = []
    native_contexts = []
    original_native_send = harness.adapter._send_with_retry

    async def native_send(**kwargs):
        native_contexts.append(h._HFC_NATIVE_HANDOFF_CONTEXT.get())
        return await original_native_send(**kwargs)

    monkeypatch.setattr(harness.adapter, "_send_with_retry", native_send)

    async def post(url, payload, timeout):
        requests.append((url, payload))
        if url == "http://127.0.0.1:1/native-handoff/recover":
            raise TimeoutError("lost synthetic recovery lookup")
        assert url == "http://127.0.0.1:1/events"
        attempts.append(payload)
        if post_failure:
            runtime.handle_post_api_request(**observed)  # late duplicate
            raise TimeoutError("lost synthetic terminal ACK")
        harness.posts.append(payload)
        return {"ok": True, "applied": True}

    monkeypatch.setattr(h, "_post_json_response", post)
    try:
        await deliver(harness, waiter=waiter)
        assert harness.staged == [True]
        assert len(previews) == 1 and "rate" not in previews[0]["data"]
        assert takes == [("physical-session", "observed-turn")]
        expected_attempts = 2 if post_failure else 1
        assert len(attempts) == expected_attempts
        assert all(payload == attempts[0] for payload in attempts)
        assert attempts[0]["event"] == "message.completed"
        assert [url for url, _ in requests] == (
            ["http://127.0.0.1:1/events"] * expected_attempts
            + (["http://127.0.0.1:1/native-handoff/recover"] if post_failure else [])
        )
        if post_failure:
            handoff = attempts[0]["data"]["native_handoff"]
            recovery_payload = requests[-1][1]
            assert recovery_payload == {
                "protocol": "hfc-native-handoff-recovery-v2",
                **{key: handoff[key] for key in (
                    "obligation_key", "content_hash", "plan_fingerprint", "route", "target_hash"
                )},
            }
            assert len(native_contexts) == 1
            assert native_contexts[0]["provisional"] is True
            assert native_contexts[0]["recovery_payload"] == recovery_payload
            assert native_contexts[0]["descriptor"]["uuid_seed"] == handoff["provisional_uuid_seed"]
        else:
            assert native_contexts == []
        assert len(harness.posts) == (0 if post_failure else 1)
        if api_calls:
            assert attempts[0]["data"]["rate"] == {
                "output_tps": 40.0, "basis": "request"
            }
        else:
            assert "rate" not in attempts[0]["data"]
        remaining = original_take("physical-session", "observed-turn")
        assert remaining is None
        assert harness.native == (["complete answer"] if post_failure else [])
        assert harness.ledger[-1] == ("final", "ingress-a", True)
        assert plugin_posts == []
        assert runtime.runtime_activity_snapshot() == (0, True)
    finally:
        runtime.close()


@pytest.mark.parametrize('harness', [V0226_FIXTURE], ids=['0226-lifecycle'], indirect=True)
@pytest.mark.parametrize('attachment_success', [None, False, True])
async def test_v0226_real_producer_scope_and_post_delivery_order(harness, monkeypatch, attachment_success):
    """Original scope/bracket/send/slot helpers; processing/transport are explicit ports."""
    events = []
    adapter = harness.adapter
    event = Event()
    authority = harness.Authority(event)
    admission_id = authority.row['admission_id']
    authority.producer_turns = {admission_id: None}
    adapter._background_tasks = set()

    async def typing(*a, **k):
        pass
    async def processing_start(*a, **k):
        pass
    async def processing_hook(name, *args):
        events.append((name, args[-1] if name == 'on_processing_complete' else None))
    def start_typing(event, stop, metadata):
        events.append(('typing-start', None))
        return asyncio.create_task(stop.wait())
    async def stop_typing(chat_id, task, **kwargs):
        await task
        events.append(('typing-stop', None))
    monkeypatch.setattr(type(adapter), 'send_typing', typing)
    monkeypatch.setattr(type(adapter), 'on_processing_start', processing_start)
    adapter._run_processing_hook = processing_hook
    adapter._start_typing_refresh = start_typing
    adapter._stop_typing_refresh = stop_typing
    if attachment_success is not None:
        harness.media = ['/tmp/synthetic-attachment.png']
        async def attachments(event, extracted, metadata, **kwargs):
            events.append(('attachment-send', attachment_success))
            kwargs['record_delivery'](SimpleNamespace(success=attachment_success))
        adapter._deliver_attachments = attachments

    async def callback():
        assert not authority.pending_deliveries
        assert len(harness.posts) == 1
        events.append(('post-delivery', None))
    adapter._post_delivery_callbacks = {'route-key': (101, callback)}
    await authority._port_drain(authority.ref)
    assert not authority.producer_turns
    assert 'route-key' not in adapter._post_delivery_callbacks
    await harness.ingress.fire_post_delivery(authority, admission_id)
    await harness.ingress.fire_post_delivery(authority, admission_id)
    names = [name for name, _ in events]
    assert names.count('typing-start') == names.count('typing-stop') == 1
    assert names.count('on_processing_start') == names.count('on_processing_complete') == 1
    assert names.index('typing-stop') < names.index('on_processing_complete') < names.index('post-delivery')
    assert names.count('post-delivery') == 1
    completed = next(value for name, value in events if name == 'on_processing_complete')
    assert completed == ('failure' if attachment_success is False else 'success')
    assert harness.posts[0]['event'] == 'message.completed'
    if attachment_success is not None:
        data = harness.posts[0]['data']
        assert data['native_delivery'] == 'required'
        assert 'obligation_key' not in data['native_handoff']


@pytest.mark.parametrize('harness', [V0226_FIXTURE], ids=['0226-slots'], indirect=True)
async def test_v0226_late_waiter_never_overwrites_new_callback(harness):
    event = Event()
    authority = harness.Authority(event)
    admission_id = authority.row['admission_id']
    old, new = lambda: None, lambda: None
    slots = harness.adapter._post_delivery_callbacks = {'route-key': (101, old)}
    harness.ingress._take_post_delivery(authority, admission_id, event.source, 'route-key')
    assert slots == {}
    slots['route-key'] = (102, new)
    authority.native_waiters.add(admission_id)
    await harness.ingress.fire_post_delivery(authority, admission_id)
    assert slots == {'route-key': (102, new)}
    assert not harness.ingress._registry(authority, 'post_delivery')


@pytest.mark.parametrize('harness', [V0226_FIXTURE], ids=['0226-callback'], indirect=True)
async def test_v0226_native_callback_failure_and_timeout_release_next_callback(harness):
    calls = []
    async def fail():
        calls.append('failed')
        raise RuntimeError('synthetic callback')
    async def wait():
        calls.append('waiting')
        try:
            await asyncio.Event().wait()
        finally:
            calls.append('cancelled')
    async def following():
        calls.append('next')
    run = harness.post_delivery.run_post_delivery_callback
    await run(fail, 0.01)
    await run(wait, 0.01)
    await run(following, 0.01)
    assert calls == ['failed', 'waiting', 'cancelled', 'next']


_RATE_PIN_ENVS = {
    '0222': 'HFC_UPSTREAM_BASELINE_0222_ROOT',
    '0224': 'HFC_UPSTREAM_LATEST_STABLE_ROOT',
    '0225': 'HFC_UPSTREAM_ISSUE456_0225_ROOT',
    '0226': 'HFC_UPSTREAM_0226_ROOT',
    'main4e58': 'HFC_UPSTREAM_LATEST_MAIN_ROOT',
    'main0ab': 'HFC_UPSTREAM_BASELINE_MAIN_0AB_ROOT',
    'cf4': 'HFC_UPSTREAM_ISSUE451_CF4_ROOT',
    'rc2': 'HFC_UPSTREAM_ISSUE451_RC2_ROOT',
    '9b904': 'HFC_UPSTREAM_ISSUE471_9B904_ROOT',
    'background_rc': 'HFC_UPSTREAM_BACKGROUND_RC_ROOT',
    'background_main': 'HFC_UPSTREAM_BACKGROUND_MAIN_ROOT',
}


@pytest.mark.parametrize('version', sorted(_RATE_PIN_ENVS))
def test_native_rate_identity_snapshot_matches_existing_pin(version):
    value = os.environ.get(_RATE_PIN_ENVS[version])
    if not value:
        if os.environ.get('HFC_REQUIRE_UPSTREAM_RATE_CONTRACT') == '1':
            pytest.fail('required rate identity pin missing: ' + version)
        pytest.skip('rate identity pin not supplied: ' + version)
    root = Path(value)
    manifest = json.loads((Path(__file__).parents[1] / 'fixtures/native_rate_scope.json').read_text())
    assert subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip() == manifest['commits'][version]
    for name, digest in manifest['files'][version].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
