"""_claim_frame must survive Hermes v1.0.8 splitting execute_admission.

v1.0.8 moved the admitted ``event`` out of ``execute_admission`` into
``_execute_claimed``; ``execute_admission`` is now a thin wrapper.  The frame
walk has to borrow the event from the inner frame or every DM turn is rejected
with ``authority-unverified``.
"""

import asyncio
from types import SimpleNamespace

from hermes_feishu_card import admission_completion as ac


def test_claim_frame_borrows_event_from_split_execute_claimed():
    expected_event = object()
    authority = object()
    ref = object()
    row = object()
    ingress = SimpleNamespace()

    async def _execute_claimed(authority, ref, row):
        event = expected_event
        return ac._claim_frame(ingress), event

    async def execute_admission(authority, ref, row):
        return await _execute_claimed(authority, ref, row)

    ingress.execute_admission = execute_admission
    ingress._execute_claimed = _execute_claimed

    claim, event = asyncio.run(execute_admission(authority, ref, row))
    assert claim is not None
    assert claim["authority"] is authority
    assert claim["ref"] is ref
    assert claim["row"] is row
    assert claim["event"] is event


def test_claim_frame_keeps_legacy_single_frame_shape():
    expected_event = object()
    authority = object()
    ref = object()
    row = object()
    ingress = SimpleNamespace()

    async def execute_admission(authority, ref, row):
        event = expected_event
        return ac._claim_frame(ingress)

    ingress.execute_admission = execute_admission

    claim = asyncio.run(execute_admission(authority, ref, row))
    assert claim is not None
    assert claim["authority"] is authority
    assert claim["ref"] is ref
    assert claim["row"] is row
    assert claim["event"] is expected_event


def test_claim_frame_without_any_event_is_unchanged():
    authority = object()
    ref = object()
    row = object()
    ingress = SimpleNamespace()

    async def execute_admission(authority, ref, row):
        return ac._claim_frame(ingress)

    ingress.execute_admission = execute_admission

    claim = asyncio.run(execute_admission(authority, ref, row))
    assert claim is not None
    assert claim.get("event") is None
