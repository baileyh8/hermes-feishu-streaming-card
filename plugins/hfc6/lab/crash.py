"""Stop only the disposable writer. The SDK response stays on the server."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import signal
import sqlite3
import sys


def ledger():
    db = (Path(os.environ["HERMES_HOME"]) / "state.db").as_uri() + "?mode=ro"
    connection = sqlite3.connect(db, uri=True)
    try:
        return connection.execute(
            "SELECT state,attempts,owner_pid FROM delivery_obligations "
            "WHERE platform='feishu' AND content LIKE 'crash-trial-%' ORDER BY content").fetchall()
    finally:
        connection.close()


async def child(adapter, make_event, bound, meta, action):
    from gateway.config import GatewayConfig
    from gateway.run import GatewayRunner
    from gateway.session import build_session_key

    runner = GatewayRunner(GatewayConfig(sessions_dir=Path(os.environ["HERMES_HOME"]) / "sessions"))
    runner.adapters[adapter.platform] = adapter
    try:
        if action == "recover":
            hits = await runner._redeliver_pending_obligations()
            assert not await runner._redeliver_pending_obligations()
            print(json.dumps({"recovered": hits}))
            return
        event = make_event(incoming="om_crash_" + action)
        source = event.source
        source.profile = "default"
        route = dict(chat_id=source.chat_id, reply_to=event.reply_to_message_id, turn_id="crash-" + action)
        if action == "patch":
            with bound(event):
                assert await adapter.send_stream_frame("", **route)
                assert await adapter.send_stream_frame("preview", **route)
                async with asyncio.timeout(5):
                    while not any(slot.message_id for slot in adapter.book.slots.values()):
                        await asyncio.sleep(0.02)
        await adapter.send_final_ledgered(event, build_session_key(source), "crash-trial-" + action,
                                          dict(meta), reply_to=event.reply_to_message_id)
        raise AssertionError("writer received a reply past the injection point")
    finally:
        runner.close_all_session_db_handles()


async def run():
    from loopback import Inbox

    class Barrier(Inbox):
        async def handle(self, request):
            hit = ((request.method == "PATCH" and self.mode == "patch") or
                   (request.method == "POST" and self.mode in {"before", "create"} and
                    request.path.endswith("/reply")))
            if hit and self.mode == "before":
                self.ready.set()
                await self.release.wait()
                from aiohttp import web
                return web.Response(status=503)
            response = await super().handle(request)
            if hit:
                assert response.status == 200
                self.ready.set()
                await self.release.wait()
            return response

    async with Barrier() as box:
        async def launch(mode):
            return await asyncio.create_subprocess_exec(
                sys.executable, "-BIS", str(Path(__file__).with_name("worker.py")), sys.argv[1],
                "enhanced", "crash-" + mode, box.domain, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE)

        trials = []
        for i, mode in enumerate(("create", "patch", "before"), 1):
            box.mode = mode
            box.ready, box.release = asyncio.Event(), asyncio.Event()
            writer = await launch(mode)
            try:
                async with asyncio.timeout(35):
                    while not box.ready.is_set():
                        if writer.returncode is not None:
                            o, e = await writer.communicate()
                            raise AssertionError((o + e)[-1600:])
                        try:
                            await asyncio.wait_for(box.ready.wait(), 0.2)
                        except TimeoutError:
                            pass
                assert ("attempting", 0, writer.pid) in ledger(), ledger()
            finally:
                if writer.returncode is None:
                    writer.kill()
                await writer.communicate()
                box.mode = ""
                box.release.set()
            assert writer.returncode == -signal.SIGKILL
            reader = await launch("recover")
            try:
                out, err = await asyncio.wait_for(reader.communicate(), timeout=40)
            finally:
                if reader.returncode is None:
                    reader.kill()
                    await reader.wait()
            assert reader.returncode == 0, (out + err)[-1600:]
            assert json.loads(out.splitlines()[-1]) == {"recovered": 1}
            assert all(s == "delivered" and n == 1 for s, n, _ in ledger()), ledger()
            ncard = sum(m.kind == "interactive" for m in box.messages.values())
            correct = all(m.threaded and m.anchor == "om_lab_root" for m in box.messages.values())
            row = {"kill": mode, "native_claims": 1, "next_sweep": 0, "cumulative_expected": i,
                   "cards": ncard, "native_copies": len(box.messages) - ncard, "anchors_ok": correct,
                   "content_ok": box.answers() == ["crash-trial-" + x for x in ("create", "patch", "before")[:i]],
                   "uuid_conflicts": box.uuid_conflicts, "requests": [r for r, _ in box.requests]}
            trials.append(row)
            print(json.dumps(row), file=sys.stderr, flush=True)
        assert all(r["cards"] == r["cumulative_expected"] and r["anchors_ok"] and r["content_ok"]
                   and not r["uuid_conflicts"] and not r["native_copies"] for r in trials), trials
        print(json.dumps(trials))
