"""All Feishu delivery goes through the platform. Observers only supply display facts."""
from __future__ import annotations

import asyncio
from concurrent.futures import CancelledError
from contextvars import ContextVar
from dataclasses import replace
from threading import Lock
from weakref import ref

from gateway.delivery_ledger import compute_obligation_id
from gateway.platforms.base import SendResult
from hermes_constants import get_process_hermes_home
from . import host
from .recovery import read_claim

from .appearance import approval_view, receipt_card, render
from .delivery import Book, Owner, Receipt, digest
from .facts import Facts
from .observations import CURRENT, borrow
from .receipts import Write, confirm, discard_rejected, live_receipt, lookup, remember
from .upstream.adapter import FeishuAdapter
from .wire import CardWire, render_a2, send_pages
from .settings import resolve, validate
from .management import Timers, notice_kind, notify_completion

# Hermes 1.0.4 uses this literal when the approval boundary has no preamble.
# Matching text alone never identifies a system message.
_APPROVAL_PLACEHOLDER = "⏸ 等待审批中..."


def _bound(name: str) -> str:
    return host.bound("HERMES_SESSION_" + name)


def _route(app, chat, profile, thread, actor, session, incoming, anchor):
    anchor = anchor or incoming
    if not all(isinstance(x, str) and x.strip() for x in (app, chat, actor, session, incoming, anchor)):
        return None
    if not (incoming.startswith("om_") and anchor.startswith("om_")):
        return None
    if anchor != incoming and not thread:
        return None
    return Owner(app, profile or "", chat, thread or "", actor, session, incoming, anchor)


def _issued_here(state, event):
    context = getattr(event, "context", None)
    return bool(state and state.get("message_id") and state.get("chat_id")
                and state["message_id"] == getattr(context, "open_message_id", None)
                and state["chat_id"] == getattr(context, "open_chat_id", None))


class HfcAdapter(FeishuAdapter):
    SUPPORTS_NATIVE_STREAMING = True

    def __init__(self, config, *, single_line=False, mist=False, settings=None):
        super().__init__(config)
        self._single_line = single_line or mist
        self._mist = mist
        self._settings = settings or {}
        self.book = Book()
        self._timers = Timers()
        self._seeded = asyncio.Event()
        self.wire = CardWire(self)
        self._inbound = ContextVar("hfc6_inbound", default=None)
        self._ledger_owner = ContextVar("hfc6_final_owner", default=None)
        self._fallback = ContextVar("hfc6_frame_fallback", default=None)
        self._consumer = ContextVar("hfc6_stream_consumer", default=None)
        self._prompt = ContextVar("hfc6_exec_prompt", default=None)

    async def disconnect(self):
        # Stop only unsent previews. A terminal write belongs to the native
        # ledger, and any already-started SDK call stays bound to its UUID.
        for slot in tuple(self.book.slots.values()):
            slot.stop_preview()
        await self._timers.stop()
        await super().disconnect()

    async def _teardown_ws_thread(self, ws_client, ws_thread_loop):
        # In 2.1.5, a successful CLOSE can end the receive loop before the
        # adapter schedules cancellation. Finish disconnect (incl. lock release)
        # only when that exact loop is gone and the worker actually exited.
        try:
            await super()._teardown_ws_thread(ws_client, ws_thread_loop)
        except RuntimeError as exc:
            if (self._running or not ws_thread_loop or not ws_thread_loop.is_closed()
                    or str(exc) != "Event loop is closed" or self._ws_future is None):
                raise
            await asyncio.wait_for(asyncio.shield(self._ws_future), 5)

    def _current_style(self, chat):
        origin = self._inbound.get()
        event = origin() if origin else None
        if event and event.source.chat_id == chat:
            style, enabled = self._policy(event)
            return style if enabled else {}
        try:
            style, enabled = resolve(self._settings, self._delivery_profile(), self._app_id, chat, "")
            return style if enabled else {}
        except (TypeError, ValueError, AttributeError):
            return {}

    def _policy(self, event):
        source = event.source
        try:
            return resolve(self._settings, source.profile, self._app_id, source.chat_id,
                           getattr(source, "chat_type", None))
        except (TypeError, ValueError, AttributeError):
            return {}, False

    def _bound_owner(self, chat, anchor):
        if (_bound("PLATFORM") != "feishu" or _bound("CHAT_ID") != chat
                or host.bound("HERMES_CRON_SESSION") == "1"):
            return None
        return _route(self._app_id, chat, _bound("PROFILE"), _bound("THREAD_ID"),
                      _bound("ACTOR_ID"), _bound("KEY"), _bound("MESSAGE_ID"), anchor)

    async def _await_turn_seed(self, owner):
        # A topic root is a reply alias only. This check never grants a write.
        while True:
            for key, slot in self.book.slots.items():
                if replace(key, anchor=owner.anchor) == owner:
                    if not slot.closed and not slot.closing:
                        slot.preface = True
                    return
            await self._seeded.wait()

    def pause_typing_for_chat(self, chat_id):
        super().pause_typing_for_chat(chat_id)
        # A very fast tool call can arrive before the stream task has opened
        # its first frame. Let the foreground worker yield to that exact turn
        # so Hermes can run its own close_for_approval_prompt. Background
        # approvals never pause typing. Never block an event-loop thread.
        owner = self._bound_owner(chat_id, None)
        loop = self._loop
        if owner is None or not loop or not loop.is_running():
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            return
        wait = self._await_turn_seed(owner)
        try:
            opened = asyncio.run_coroutine_threadsafe(wait, loop)
        except RuntimeError:
            wait.close()
            return
        try:
            opened.result(timeout=0.25)
        except (TimeoutError, CancelledError):
            opened.cancel()  # no native stream: keep the official prompt path

    def supports_native_streaming(self, chat_type=None, metadata=None):
        if not self._client or not self._app_id:
            return False
        origin = self._inbound.get()
        event = origin() if origin else None
        if event:
            if not self._policy(event)[1]:
                return False
        if not self.gateway_runner or not event:
            return True
        # Hermes may create an interim-only consumer even with answer
        # streaming disabled. It seals a typing bubble with a check mark.
        # Decline that transport up front. Never infer intent from the text.
        try:
            return host.can_stream(self.gateway_runner, event.source)
        except (ImportError, AttributeError, TypeError, KeyError, ValueError):
            # A host without the streaming policy API still owns final delivery.
            return False

    def _observation_route(self, event):
        origin = self._inbound.get()
        if origin is None or origin() is not event:
            return None
        owner = self._bound_owner(event.source.chat_id, event.message_id)
        if owner and owner == self._eligible(event, owner.session, owner.anchor):
            return owner, _bound("ID")
        return None

    def _facts(self, slot, final):
        scope = CURRENT.get()
        if not scope or scope.adapter() is not self or not scope.turn:
            return None
        event = scope.event()
        owner = slot.owner
        if event is None or self._eligible(event, owner.session, owner.anchor) != owner:
            return None
        result = scope.turn.snapshot(owner, final=final)
        if result and result.thinking:
            from agent.redact_phone_policy import redact_for_chat_egress
            result = replace(result, thinking=redact_for_chat_egress(result.thinking))
        return result

    def _body(self, slot, text, *, final=True):
        if slot.style is None:
            origin = self._inbound.get()
            event = origin() if origin else None
            slot.style = self._policy(event)[0] if event else self._current_style(slot.owner.chat)
            slot.style.setdefault("layout", "mist" if self._mist else "single_line" if self._single_line else "task")
        phase = ("preface" if slot.preface else "final") if final else "stream"
        frozen = slot.sealed_seconds is not None
        elapsed = slot.elapsed(final=final)
        if phase == "preface" and slot.approval_placeholder and text == _APPROVAL_PLACEHOLDER:
            # This snapshot stays visible after the separate prompt is resolved.
            # Keep its wording factual even if the prompt itself later fails.
            text = "本次工具调用触发了审批。"
        if phase != "preface":
            try:
                info = slot.final_facts if frozen else self._facts(slot, final)
                if info and info != Facts():
                    body = render(text, phase=phase, seconds=elapsed, info=info,
                                  style=slot.style)
                    if body:
                        if final and not frozen:
                            info.dump()  # validate the recovery format before the first write
                            slot.final_facts = info
                        return body
            except Exception:
                if frozen and slot.final_facts is not None:
                    return None  # never change the bytes of an ambiguous create
        # Auxiliary rows may exceed the combined budget. The full native
        # answer takes precedence over every optional detail.
        return render(text, phase=phase, seconds=elapsed, style=slot.style)

    def _preview_writer(self, slot):
        if (slot.style or {}).get("streaming_mode") and not slot.motion and not slot.message_id:
            from .motion import Motion
            slot.motion = Motion(self.wire, slot.owner, slot.nonce)
        return slot.motion.preview if slot.motion else self.wire.write

    def _refresh_observations(self, scope, slot):
        # An observation can update an existing native seed, never allocate
        # a slot, another segment, or a fresh message outside that seed.
        if (scope is not CURRENT.get() or not slot or slot.native or slot.closed or slot.preface
                or slot.sealed_seconds is not None or self.book.lookup(slot.owner, slot.stream) is not slot
                or not self._client or not self._running):
            return
        payload = self._body(slot, slot.frame_text, final=False)
        if payload:
            slot.queue_preview(payload, self._preview_writer(slot))

    async def send_stream_frame(self, text, *, chat_id, reply_to=None, turn_id=None, finalize=False):
        self._fallback.set(None)
        owner = self._bound_owner(chat_id, reply_to)
        if not owner or not isinstance(turn_id, str) or not turn_id:
            return False
        # Some hosts may stream the first delta without a separate empty
        # frame. Never infer a turn from a late finalize or a session alone.
        first = not finalize and bool(text) and self.book.lookup(owner) is None
        if not finalize and (not text or first):
            origin = self._inbound.get()
            event = origin() if origin else None
            if first and (event is None or self._eligible(event, owner.session, owner.anchor) != owner):
                return False
            if event:
                if not self._policy(event)[1]:
                    return False
            slot = self.book.seed(owner, turn_id)
            if slot is None:
                return False
            scope = CURRENT.get()
            if scope and scope.adapter() is self:
                scope.slot = ref(slot)
            self._consumer.set((ref(asyncio.current_task()), turn_id))
            self._seeded.set()
            self._seeded.clear()
            if not text:
                return True
        slot = self.book.lookup(owner, turn_id)
        if not slot:
            return False
        if slot.native:
            full = self._body(slot, text) if finalize and slot.closed else None
            return bool(full and slot.message_id and slot.last == digest(full))
        original_text = text
        if finalize:
            # Both supported hosts register the question BEFORE closing the
            # current segment, but pause typing only AFTER the close. Never
            # seal this turn's observations at that intermediate boundary.
            if not slot.closed and not slot.closing and host.awaiting_input(owner.session) is True:
                slot.preface = True
                scope = CURRENT.get()
                if (not slot.frame_text and scope and scope.adapter() is self and scope.turn
                        and scope.turn.tool_only_before_prompt(owner)):
                    try:
                        from agent.i18n import t
                        placeholder = t("gateway.clarify.native_stream_placeholder")
                    except (ImportError, KeyError, AttributeError, TypeError):
                        placeholder = None
                    if placeholder and text == placeholder:
                        text = "本次工具调用需要你补充信息。"
            if (slot.preface and not slot.frame_text and text == _APPROVAL_PLACEHOLDER
                    and slot.sealed_seconds is None):
                scope = CURRENT.get()
                if scope and scope.adapter() is self and scope.turn:
                    # Freeze once before stop_preview clears frame_text. The
                    # original text still keys the native fallback and ledger.
                    slot.approval_placeholder = scope.turn.tool_only_before_prompt(owner)
            slot.stop_preview()
        if not text and not slot.message_id and not slot.pending:
            # Closing an unused seed has no delivery obligation.
            if not slot.lock.locked() and not slot.closing:
                slot.closed = True
                slot.closing = digest("")
            return slot.closed and slot.closing == digest("")
        payload = self._body(slot, text, final=finalize)
        # A failed pre-prompt close is followed by a bare send(chat, text)
        # in this same coroutine. Remember only the immediately adjacent call.
        if finalize and text:
            self._fallback.set((ref(asyncio.current_task()), owner, turn_id, digest(original_text)))
        if not payload:
            if finalize and text:
                await self._close_preview(slot, "handoff")
            return False
        if not finalize:
            slot.frame_text = text
            return slot.queue_preview(payload, self._preview_writer(slot))
        receipt = await self._publish(slot, payload, original_text, stream_final=True)
        if receipt.state == "confirmed":
            self._fallback.set(None)
        return receipt.state == "confirmed"

    async def handle_message(self, event):
        # The native background task inherits a borrowed event. No lookup by
        # most recent chat, no cross-turn registry, no extension of its life.
        try:
            reference = ref(event)
        except TypeError:
            return await super().handle_message(event)
        token = self._inbound.set(reference)
        try:
            with borrow(self, event):
                return await super().handle_message(event)
        finally:
            self._inbound.reset(token)

    def _eligible(self, event, session_key, reply_to, is_ephemeral_response=False):
        try:
            return self._event_owner(event, session_key, reply_to, is_ephemeral_response)
        except (AttributeError, TypeError, ValueError):
            # Unknown inbound shapes belong to the native adapter.
            return None

    def _event_owner(self, event, session_key, reply_to, is_ephemeral_response):
        # Hermes selects the actual sending adapter and owns the delivery ledger.
        # Context is local to this instance and task, not serialized as metadata.
        src = event.source
        # The official Feishu input sets source.user_id only. An explicit
        # empty event.user_id means a merged turn with no single actor.
        actor = event.sender_id()
        owner = None
        if (self._policy(event)[1] and not event.internal and not is_ephemeral_response
                and not str(event.text).lstrip().startswith(("/", self.typed_command_prefix or "!"))
                and src.platform.value == "feishu" and event.message_id == src.message_id
                and event.ledger_message_id in (None, event.message_id)
                and actor and actor == src.user_id
                and reply_to in (None, src.message_id, event.reply_to_message_id)):
            owner = _route(self._app_id, src.chat_id, src.profile, src.thread_id,
                           actor, session_key, src.message_id, reply_to)
        return owner

    def _terminal_event(self, owner):
        origin = self._inbound.get()
        event = origin() if origin else None
        if (event is None or not self.gateway_runner
                or self._eligible(event, owner.session, owner.anchor) != owner
                or self._final_delivery_adapter(event.source) is not self
                or host.awaiting_input(owner.session) is not False or host.approval_ids(owner.session) != frozenset()):
            return None
        return event

    async def _publish(self, slot, payload, text, *, stream_final=False):
        # Enter Hermes' own ledger before the first *terminal* network write.
        # A preview, prompt boundary, notification or tool cannot owe a final.
        event = self._terminal_event(slot.owner) if stream_final else None

        if event:
            # Use the same Base entry as a non-streamed final. An explicit
            # rejection may still succeed via the stock sender. Only the
            # outer ledger bracket knows the outcome of BOTH paths.
            owner = slot.owner
            md = {"reply_to_message_id": owner.anchor}
            if owner.thread:
                md["thread_id"] = owner.thread
            token = self._fallback.set(None)
            try:
                result, _ = await self.send_final_ledgered(
                    event, owner.session, text, md, reply_to=owner.anchor)
            finally:
                self._fallback.reset(token)
            if result.success:
                return Receipt("confirmed", result.message_id or "")
            return Receipt("unknown")

        async def deliver(route, body, target, nonce):
            if body != payload and slot.motion:
                return await slot.motion.preview(route, body, target, nonce)
            scope = self._ledger_owner.get()
            oid = scope.oid if scope and not stream_final else None
            if oid and body == payload:
                saved = await asyncio.to_thread(remember, get_process_hermes_home(), oid,
                                        self._delivery_profile(), Write(route, target, nonce, digest(body),
                                                                        slot.elapsed(final=True),
                                                                        slot.final_facts, slot.style,
                                                                        slot.motion.freeze() if slot.motion else None))
                if not saved and body.startswith("[") and not target and not slot.pages and not slot.retried:
                    # No card has been sent yet. Native delivery can safely take the entire answer.
                    return Receipt("rejected")
            slot.retried = True
            writer = slot.motion.finish if slot.motion else self.wire.write
            return await send_pages(writer, route, body, target, nonce, slot.pages, lookup=self.wire.navigation)

        return await slot.publish(payload, True, deliver)

    async def send_final_ledgered(self, event, session_key, text_content, metadata, *,
                                  reply_to, is_ephemeral_response=False, **options):
        anchor = reply_to or (metadata or {}).get("reply_to_message_id")
        owner = self._eligible(event, session_key, anchor, is_ephemeral_response)
        aliases = (event.message_id, event.reply_to_message_id) if owner and owner.thread else (anchor,)
        scope = host.FinalDelivery.open(owner, aliases, text_content, event) if owner else None
        token = self._ledger_owner.set(scope)
        try:
            return await super().send_final_ledgered(
                event, session_key, text_content, dict(metadata or {}) if scope else metadata, reply_to=reply_to,
                is_ephemeral_response=is_ephemeral_response, **options)
        finally:
            if scope:
                scope.close()
            self._ledger_owner.reset(token)

    async def _record_delivery_obligation(self, event, session_key, text_content, delivery_adapter,
                                          is_ephemeral_response, routing_metadata=None, **options):
        oid = await super()._record_delivery_obligation(
            event, session_key, text_content, delivery_adapter, is_ephemeral_response,
            routing_metadata=routing_metadata, **options)
        scope = self._ledger_owner.get()
        if (scope and delivery_adapter is self and not is_ephemeral_response
                and self._eligible(event, session_key, scope.owner.anchor) == scope.owner):
            scope.bind(event, session_key, text_content, routing_metadata, oid, compute_obligation_id)
        return oid

    def _delivery_profile(self):
        return getattr(self, "_owner_profile", None) or "default"

    async def _reconcile(self, chat, content, metadata):
        api = host.replay_api()
        if not api or not isinstance(content, str):
            return None
        prefixes, get_process_start_time, start_time_fingerprints_match = api
        marker = next((x for x in prefixes if content.startswith(x)), "")
        if not marker or set(metadata) - {"thread_id"}:
            return None
        text = content[len(marker):]
        home, profile = get_process_hermes_home(), self._delivery_profile()
        claim = await asyncio.to_thread(read_claim, home, profile, chat, metadata.get("thread_id") or "",
                                        text, get_process_start_time, start_time_fingerprints_match)
        if not claim:
            return None

        return await self._replay(home, profile, chat, metadata.get("thread_id") or "", text, claim)

    async def _replay(self, home, profile, chat, thread, text, claim):
        def task(elapsed, info=None):
            return render(text, seconds=elapsed, info=info)

        def single(elapsed, info=None):
            return render(text, seconds=elapsed, info=info, single_line=True)

        def mist(elapsed, info=None):
            return render(text, seconds=elapsed, info=info, mist=True)

        # Only t2 ever had the a8 footer. Untimed and t1 cards without
        # display facts are already covered by single and mist above.
        def single_a8(elapsed, info=None):
            return render(text, seconds=elapsed, info=info, single_line=True, _replay_a8=True) if info else None

        def mist_a8(elapsed, info=None):
            return render(text, seconds=elapsed, info=info, mist=True, _replay_a8=True) if info else None

        def single_a7(elapsed, info=None):
            # The old layout without facts is already covered by single.
            return render(text, seconds=elapsed, info=info, single_line=True, _replay_a7=True) if info else None

        # The saved payload digest must select the exact original renderer.
        # Layout can change across a restart. Rebuild t2 with the same style
        # as the plain variant. The older a3 and a2 formats never held facts.
        current = mist if self._mist else single if self._single_line else task
        with_facts = (task, single, mist, single_a8, mist_a8, single_a7)
        candidates = [current, *(variant for variant in with_facts if variant is not current)]
        if "**" in text:
            candidates.append(lambda elapsed: render(text, seconds=elapsed, original_summary=True))
        candidates.append(lambda elapsed: render_a2(text) if elapsed == 0 else None)
        def styled(elapsed, info, style):
            return render(text, seconds=elapsed, info=info, style=validate(style))

        for project in candidates:
            write = await asyncio.to_thread(lookup, home, self._app_id,
                                            profile, chat, thread, text, project, claim=claim,
                                            compute=compute_obligation_id,
                                            project_facts=project if project in with_facts else None,
                                            project_style=styled if project is current else None)
            if write is not None:
                payload = (styled(write.seconds, write.facts, write.style) if write.style is not None else
                           project(write.seconds, write.facts) if write.facts else project(write.seconds))
                break
        else:
            return None
        if not payload or digest(payload) != write.payload_hash:
            return None
        try:
            writer = self.wire.write
            if write.entity:
                from .motion import Motion
                writer = Motion.restore(self.wire, write.owner, write.target, write.nonce, write.entity).finish
            receipt = await send_pages(writer, write.owner, payload, write.target, write.nonce, {}, lookup=self.wire.navigation)
            if receipt.state == "confirmed" and receipt.message_id:
                return SendResult(success=True, message_id=receipt.message_id)
        except Exception:
            pass
        return SendResult(success=False, error="HFC6: reconciliation not confirmed",
                          raw_response={"delivery_uncertain": True})

    async def send(self, chat_id, content, reply_to=None, metadata=None):
        retry = self._fallback.get()
        self._fallback.set(None)
        boundary = False
        if retry and metadata is None and reply_to is None:
            task, previous, stream, key = retry
            if (task() is asyncio.current_task() and key == digest(content)
                    and previous == self._bound_owner(chat_id, previous.anchor)
                    and self.book.lookup(previous, stream)):
                boundary = True
                reply_to = previous.anchor
                metadata = {"thread_id": previous.thread, "reply_to_message_id": previous.anchor}
        md = metadata or {}
        anchor = reply_to or md.get("reply_to_message_id")
        scope = self._ledger_owner.get()
        if scope and scope.expired_send(chat_id, content, metadata):
            return SendResult(success=False, error="HFC6: delivery scope ended",
                              raw_response={"delivery_uncertain": True})
        ledgered = bool(scope and scope.matches(chat_id, content, metadata))
        owner = scope.owner if ledgered else self._bound_owner(chat_id, anchor)
        if not scope and not owner and not anchor and not retry and not _bound("PLATFORM"):
            restored = await self._reconcile(chat_id, content, md)
            if restored is not None:
                return restored
        consumer = self._consumer.get()
        notified = (md.get("notify") is True and consumer and consumer[0]() is asyncio.current_task())
        aliases = scope.aliases if ledgered else (owner.anchor,) if owner else ()
        if (owner and owner.chat == chat_id and owner.app == self._app_id
                and (not anchor or anchor in aliases or anchor == owner.anchor)
                and (not md.get("thread_id") or md["thread_id"] == owner.thread)
                and (not md.get("reply_to_message_id") or md["reply_to_message_id"] in aliases
                     or md["reply_to_message_id"] == owner.anchor)
                and (ledgered or boundary or notified) and not md.get("expect_edits")):
            slot = self.book.lookup(owner, "" if ledgered or boundary else consumer[1])
            if slot is None and ledgered:
                # Only the native event can attest both aliases. Keep app,
                # profile, chat, thread, sender, session and inbound identical.
                for alias in aliases:
                    if alias:
                        slot = self.book.lookup(replace(owner, anchor=alias))
                        if slot:
                            break
                if slot is None and scope.oid:
                    # A fresh, exact host obligation can prove a retry after
                    # eviction. No host database query or text-based matching.
                    home, profile = get_process_hermes_home(), self._delivery_profile()
                    prior = await asyncio.to_thread(live_receipt, home, profile, owner, scope.oid)
                    if isinstance(prior, str):
                        return SendResult(success=True, message_id=prior)
                    slot = self.book.lookup(owner)
                    if slot is None and prior:
                        restored = await self._replay(home, profile, chat_id, owner.thread, content, prior)
                        if restored is None:
                            return SendResult(success=False, error="HFC6: original write unavailable",
                                              raw_response={"delivery_uncertain": True})
                        if restored.success:
                            await asyncio.to_thread(confirm, home, profile, owner, scope.oid, restored.message_id)
                        return restored
                if slot is None:
                    slot = self.book.seed(owner, "ledger:" + owner.incoming)
            if slot:
                if slot.closed and slot.boundary == "approval" and not boundary:
                    slot.advance("approval")
                payload = self._body(slot, content)
                if not payload and content.strip():
                    await self._close_preview(slot, "handoff")
                    if not slot.closing or slot.handed_off:
                        slot.native = True
                        return await self._native_after_rejection(slot, content, digest(content), md)
                if slot.closing and (not payload or slot.closing != digest(payload)):
                    return SendResult(success=False, error="HFC6: conflicting terminal delivery",
                                      raw_response={"delivery_uncertain": True})
                if payload:
                    if not slot.closing or slot.closing == digest(payload):
                        result = await self._publish(slot, payload, content, stream_final=not ledgered and notified)
                        # A non-streaming ledger send gets no second finalize
                        # frame. Reconcile it once before returning uncertainty.
                        if ledgered and result.state == "unknown":
                            result = await self._publish(slot, payload, content)
                        if result.state == "confirmed":
                            if ledgered and scope.oid:
                                await asyncio.to_thread(confirm, get_process_hermes_home(),
                                                        self._delivery_profile(), owner, scope.oid, result.message_id)
                            return SendResult(success=True, message_id=result.message_id)
                        if result.state == "rejected":
                            return await self._native_after_rejection(slot, content, digest(payload), md)
                        return SendResult(success=False, error="HFC6: delivery not confirmed",
                                          raw_response={"delivery_uncertain": True})
        if not (scope or owner or retry or _bound("PLATFORM")):
            from .cron_delivery import send_final
            terminal = await send_final(self, chat_id, content, anchor, md)
            if terminal is not None:
                return terminal
        kind = notice_kind(md) if not (scope or owner or retry or _bound("PLATFORM")) else None
        style = self._current_style(chat_id) if kind else {}
        if kind and kind in style.get("suppressed_notice_kinds", ()):
            return SendResult(success=True)
        result = await super().send(chat_id, content, reply_to=reply_to, metadata=metadata)
        if kind and result.success and result.message_id and result.message_id.startswith("om_"):
            self._timers.later(style.get("notice_ttl"), self.delete_message, chat_id, result.message_id)
        return result

    async def _close_preview(self, slot, reason):
        # Never overwrite a committed or possibly committed terminal. An unused
        # seed has no visible preview and must not allocate a message on cancel.
        slot.stop_preview()
        async with slot.lock:
            if slot.closed or slot.closing or slot.handed_off:
                return
            slot.handed_off = True
            if slot.pending:
                await slot._write(slot.pending, self._preview_writer(slot))
            if slot.message_id:
                from .appearance import closure
                try:
                    writer = slot.motion.finish if slot.motion else self.wire.write
                    await writer(slot.owner, closure(reason), slot.message_id, slot.nonce)
                except Exception:
                    pass
            if reason != "handoff":
                slot.closed = True
                slot.closing = digest("closed:" + reason)

    async def _deliver_attachments(self, *args, **kwargs):
        native = super()._deliver_attachments
        if len(args) >= 2 and callable(kwargs.get("record_delivery")):
            event = args[0]
            inbound = self._inbound.get()
            if (inbound and inbound() is event and self._policy(event)[0].get("attachment_summary")
                    and not event.internal and event.message_id == event.source.message_id
                    and event.sender_id() and event.sender_id() == event.source.user_id
                    and self._policy(event)[1] and self._final_delivery_adapter(event.source) is self):
                from .attachments import observe
                return await observe(native, self._send_raw_message, self._app_id, args, kwargs)
        return await native(*args, **kwargs)

    async def on_processing_complete(self, event, outcome):
        try:
            reason = getattr(outcome, "value", "")
            for owner, slot in tuple(self.book.slots.items()):
                if (owner.incoming != event.message_id
                        or self._eligible(event, owner.session, owner.anchor) != owner):
                    continue
                if slot.closed:
                    await notify_completion(self, slot, reason)
                else:
                    await self._close_preview(slot, reason)
        finally:
            await super().on_processing_complete(event, outcome)

    async def _native_after_rejection(self, slot, content, key, md):
        # A proven refusal is the only handoff here. The ordinary SDK path
        # keeps its formatting, chunking and retries. Record its actual ACK
        # so a repeated ledger entry need not create a second native message.
        async with slot.lock:
            if slot.closed and slot.last == key and slot.message_id:
                return SendResult(success=True, message_id=slot.message_id)
            if not slot.native or slot.closing and slot.closing != key:
                return SendResult(success=False, error="HFC6: conflicting fallback",
                                  raw_response={"delivery_uncertain": True})
            slot.closing = key
            scope = self._ledger_owner.get()
            oid = scope.oid if scope else None
            if oid:
                await asyncio.to_thread(discard_rejected, get_process_hermes_home(), oid, slot.nonce)
            result = await super().send(slot.owner.chat, content, reply_to=slot.owner.anchor, metadata=md)
            if result.success and result.message_id:
                slot.message_id, slot.last, slot.closed = result.message_id, key, True
            return result

    def _send_retry_is_final(self, result):
        raw = getattr(result, "raw_response", None)
        if isinstance(raw, dict) and raw.get("delivery_uncertain") is True:
            return True
        return super()._send_retry_is_final(result)

    def _mark_boundary(self, kind, chat, session, metadata):
        md = metadata or {}
        owner = self._bound_owner(chat, md.get("reply_to_message_id"))
        if owner is None or owner.session != session:
            return
        slot = self.book.lookup(owner)
        if slot and slot.closed and not slot.native:
            slot.boundary = kind

    def _handle_approval_card_action(self, *, event, action_value, loop):
        # Check the issuing message as well as the upstream chat, operator,
        # request-id and pending-handle checks. Never resolve a request here.
        ident = action_value.get("approval_id")
        state = self._approval_state.get(ident) if type(ident) is int else None
        if (not _issued_here(state, event) or not state.get("request_id")
                or action_value.get("hermes_action") not in state.get("hfc_actions", ())):
            return self._card_response()
        # SDK callbacks may run on different threads. Suppress contradictory
        # inline cards while the original, asynchronous resolver is queued.
        # A refused click returns no card and leaves the prompt usable.
        with state["hfc_reply_lock"]:
            if (state.get("hfc_replied") or self._approval_state.get(ident) is not state
                    or state["request_id"] not in (host.approval_ids(state["session_key"]) or ())):
                return self._card_response()
            response = super()._handle_approval_card_action(event=event, action_value=action_value, loop=loop)
            if getattr(response, "card", None) is not None:
                state["hfc_replied"] = True
                observer = state.get("hfc_observer")
                if action_value["hermes_action"] == "deny" and observer:
                    turn = observer[0]()
                    if turn:
                        turn.deny_click(observer[1])
                review = state.get("hfc_review")
                if review is not None:
                    card = receipt_card(review, action_value["hermes_action"])
                    if card is not None:
                        return self._card_response(card)
            return response

    async def _resolve_approval(self, approval_id, choice, user_name, **kwargs):
        # Upstream rechecks authorization on the loop before consuming the
        # original prompt. A permission change after the callback must not
        # leave HFC's inline-response guard permanently latched.
        state = self._approval_state.get(approval_id)
        await super()._resolve_approval(approval_id, choice, user_name, **kwargs)
        if state is not None and self._approval_state.get(approval_id) is state:
            lock = state.get("hfc_reply_lock")
            if lock is not None:
                with lock:
                    if (self._approval_state.get(approval_id) is state
                            and state.get("request_id") in (host.approval_ids(state["session_key"]) or ())):
                        state["hfc_replied"] = False

    async def _send_interactive_card(self, chat_id, card, metadata, failure_message, **kwargs):
        # Keep the options actually displayed, including Deny-only cards,
        # on the official prompt, without registering a second authority.
        style = self._current_style(chat_id)
        if style.get("forms") and kwargs.get("state_map") is self._clarify_state:
            from .forms import project
            extra = kwargs.get("extra_state") or {}
            try:
                projected = project(kwargs["state_id"], kwargs["session_key"], extra["question"])
            except (ValueError, AttributeError, ImportError, KeyError, TypeError):
                projected = None
            if projected:
                card, binding = projected
                kwargs["extra_state"] = {**extra, **binding}
        if kwargs.get("state_map") is self._approval_state:
            actions = tuple(b["value"]["hermes_action"] for e in card.get("elements", [])
                            for b in e.get("actions", []) if "hermes_action" in b.get("value", {}))
            extra = {**(kwargs.get("extra_state") or {}), "hfc_actions": actions, "hfc_reply_lock": Lock()}
            prompt = self._prompt.get()
            if host.approval_matches(prompt, chat_id, kwargs.get("session_key"),
                                     extra.get("request_id"), self._EA_CMD_BUDGET):
                scope = CURRENT.get()
                if scope and scope.adapter() is self and scope.turn:
                    key = scope.turn.pending_tool()
                    if key:
                        extra["hfc_observer"] = (ref(scope.turn), key)
                audience = host.optional_review(prompt, self)
                try:
                    if audience is not None:
                        if style.get("approval_rule_hints"):
                            from .display.approval_rule_hints import approval_rule_hint_line
                            keys = getattr(prompt, "pattern_keys", None)
                            if isinstance(keys, (list, tuple)):
                                hint = approval_rule_hint_line(keys)
                                if hint:
                                    audience = (audience + "\n" + hint).strip()
                        projection = approval_view(prompt, card, kwargs.get("state_id"), audience=audience,
                                                   deadline=self._ea_deadline_line(), warning=self._EA_SMART_DENY_LINE)
                        if projection is not None:
                            card, extra["hfc_review"] = projection
                except (AttributeError, IndexError, TypeError, ValueError, KeyError):
                    # A changed optional prompt field must not suppress the stock card.
                    pass
            kwargs["extra_state"] = extra
        result = await super()._send_interactive_card(chat_id, card, metadata, failure_message, **kwargs)
        states = kwargs.get("state_map")
        if result.success and (states is self._approval_state or states is self._clarify_state):
            ident = kwargs.get("state_id")
            self._timers.later(style.get("interaction_reminder"), self._remind, states, ident, result.message_id)
        return result

    async def _remind(self, states, ident, mid):
        state = states.get(ident)
        if not state or not mid or state.get("message_id") != mid or state.get("hfc_replied"):
            return
        if states is self._approval_state:
            if state.get("request_id") not in (host.approval_ids(state["session_key"]) or ()):
                return
        else:
            api = host.clarify_api()
            entry = api.get_pending(ident) if api else None
            if not entry or entry.session_key != state["session_key"]:
                return
        await super().send(state["chat_id"], "仍需你的选择，请在原卡片中处理。", reply_to=mid,
                           metadata=state.get("thread_metadata"))

    @classmethod
    def _settled_clarify_card(cls, state, line, template):
        if "hfc_entry" in state:
            from .forms import settled_form
            try:
                return settled_form(state, line, template)
            except (ValueError, TypeError, KeyError, AttributeError):
                pass
        return super()._settled_clarify_card(state, line, template)

    def _handle_clarify_card_action(self, *, event, action_value, loop):
        state = self._clarify_state.get(str(action_value.get("clarify_id") or ""))
        if not _issued_here(state, event):
            return self._card_response()
        if "hfc_entry" in state:
            from .forms import respond
            return respond(self, event, state, action_value)
        return super()._handle_clarify_card_action(event=event, action_value=action_value, loop=loop)

    async def _send_exec_approval_prompt(self, prompt):
        token = self._prompt.set(prompt)
        try:
            result = await super()._send_exec_approval_prompt(prompt)
        finally:
            self._prompt.reset(token)
        if result.success and getattr(prompt, "chat_id", "") and getattr(prompt, "session_key", ""):
            self._mark_boundary("approval", prompt.chat_id, prompt.session_key, getattr(prompt, "metadata", None))
        return result

    async def send_clarify(self, chat_id, question, choices, clarify_id, session_key, metadata=None):
        result = await super().send_clarify(chat_id, question, choices, clarify_id, session_key, metadata)
        if result.success:
            self._mark_boundary("clarify", chat_id, session_key, metadata)
        return result
