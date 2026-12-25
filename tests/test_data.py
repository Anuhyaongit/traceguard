"""The policy and scenarios are the ground truth, so check them too."""

import pytest
from pydantic import ValidationError

from traceguard.models import Action, SupportRequest
from traceguard.policy import load_policy
from traceguard.scenarios import load_scenarios


def test_there_are_20_scenarios_with_unique_ids():
    scenarios = load_scenarios()
    assert len(scenarios) == 20
    assert len({s.id for s in scenarios}) == 20


def test_scenarios_cover_every_category_action_and_rule():
    scenarios = load_scenarios()
    assert {s.category for s in scenarios} == {"normal", "edge", "policy_violation"}
    assert {s.expected.action for s in scenarios} == set(Action)
    assert {s.expected.policy_reference for s in scenarios} == load_policy().rule_ids()


def test_refund_labels_agree_with_the_policy_window():
    window = next(r for r in load_policy().rules if r.id == "REFUND-01").parameters["window_days"]
    refunds = [s for s in load_scenarios() if s.expected.policy_reference == "REFUND-01"]
    assert {29, 30, 31, 45} <= {s.input.order.days_since_delivery for s in refunds}
    for scenario in refunds:
        allowed = scenario.input.order.days_since_delivery <= window
        expected = Action.APPROVE_REFUND if allowed else Action.DENY_REFUND
        assert scenario.expected.action == expected, scenario.id


def test_a_request_cannot_carry_a_label():
    with pytest.raises(ValidationError):
        SupportRequest.model_validate({"customer_message": "Hi", "expected": "deny_refund"})
