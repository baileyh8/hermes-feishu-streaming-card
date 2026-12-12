"""Unverified Hermes sources: card delivery must not silently fall back to text.

When no pinned admission cohort matches the loaded ``gateway.session_ingress`` /
``gateway.session_authority`` sources (a Hermes release whose topology HFC does
not carry yet), the upstream fallback keeps the native text path and the
conversation card is never emitted. The opt-in fallback below routes such turns
through the ordinary card path instead, without ever granting an exact-admission
ACK on unverified sources.
"""

from contextvars import ContextVar
from types import ModuleType, SimpleNamespace
import sys

import pytest

from hermes_feishu_card import admission_completion as ac
from hermes_feishu_card import hook_runtime as hr

ENV = ac.ORDINARY_ON_UNVERIFIED_SOURCE_ENV


class Event:
    _claimed_owner = ("session", 1)
    message_id = "om_test_0001"


@pytest.fixture
def unverified_ingress(monkeypatch):
    """An admitted turn whose sources match no pinned cohort."""

    gateway = ModuleType("gateway")
    ingress = ModuleType("gateway.session_ingress")
    authority = ModuleType("gateway.session_authority")
    active = ContextVar("executing_admission", default=False)
    ingress.executing_admission = active
    active.set(True)
    monkeypatch.setitem(sys.modules, "gateway", gateway)
    monkeypatch.setitem(sys.modules, "gateway.session_ingress", ingress)
    monkeypatch.setitem(sys.modules, "gateway.session_authority", authority)
    return ingress


def _values():
    source = SimpleNamespace(
        platform="feishu",
        chat_id="oc_test",
        user_id="ou_test",
        thread_id="",
        profile_id=None,
    )
    return {"source": source, "event": Event(), "message_id": "om_test_0001",
            "answer": "hello", "agent_result": {}}


def test_unverified_source_keeps_native_by_default(unverified_ingress, monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    assert ac.cohort_verified() is False
    assert ac.mode(_values()) == "native"


def test_unverified_source_opt_in_uses_ordinary_path(unverified_ingress, monkeypatch):
    monkeypatch.setenv(ENV, "1")
    assert ac.mode(_values()) == "ordinary"


def test_unverified_source_opt_in_values(monkeypatch):
    for value in ("1", "true", "YES", "on"):
        monkeypatch.setenv(ENV, value)
        assert ac.ordinary_on_unverified_source() is True
    for value in ("", "0", "false", "no", "off"):
        monkeypatch.setenv(ENV, value)
        assert ac.ordinary_on_unverified_source() is False


def test_claimed_owner_after_admission_exits(unverified_ingress, monkeypatch):
    """Delivery can run after executing_admission left scope; the card must survive."""
    unverified_ingress.executing_admission.set(False)
    monkeypatch.delenv(ENV, raising=False)
    assert ac.mode(_values()) == "native"
    monkeypatch.setenv(ENV, "1")
    assert ac.mode(_values()) == "ordinary"


def test_exact_staging_requires_handoff(unverified_ingress, monkeypatch):
    """An unverified source must never stage: the stage would never be consumed."""

    monkeypatch.setenv(ENV, "1")
    monkeypatch.setattr(hr, "_exact_base_delivery_hook_available", lambda: True)
    assert ac.mode(_values()) == "ordinary"
    assert hr.can_stage_exact_base_completion(_values()) is False


def test_ordinary_warning_is_emitted_once(unverified_ingress, monkeypatch):
    monkeypatch.setenv(ENV, "1")
    seen = []
    monkeypatch.setattr(hr, "_hfc_warn", seen.append)
    monkeypatch.setattr(hr, "_ORDINARY_CARD_PATH_WARNED", False, raising=False)
    values = _values()
    hr.admission_completion_mode(values)
    hr.admission_completion_mode(values)
    assert len([line for line in seen if "ordinary card path" in line]) == 1
