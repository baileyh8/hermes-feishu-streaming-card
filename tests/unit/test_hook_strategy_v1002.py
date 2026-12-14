"""Regression: v1.0.2 semver must not widen the calendar release strategy."""
import pytest

from hermes_feishu_card.install.detect import _select_hook_strategy


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("v1.0.2", "gateway_run_013_plus"),
        ("1.0.2", "gateway_run_013_plus"),
        ("v1.0.0", "gateway_run_013_plus"),
        ("v0.13.0", "gateway_run_013_plus"),
        ("v2026.5.0", "gateway_run_013_plus"),
        ("v2026.7.1", "gateway_run_013_plus"),
        ("v2026.4.23", "legacy_gateway_run"),
        ("v2026.4.30", "legacy_gateway_run"),
        ("v0.12.9", "legacy_gateway_run"),
    ],
)
def test_semver_and_calendar_hook_strategy_are_distinct(version, expected):
    assert _select_hook_strategy(version) == expected
