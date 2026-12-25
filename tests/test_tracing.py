from datetime import datetime

import pytest

from tests.conftest import GOOD_DECISION, api_reply
from traceguard.models import OrderDetails, SupportRequest
from traceguard.tracing import sanitize


def test_trace_has_every_field_day_2_needs(agent, read_traces):
    result = agent.handle(SupportRequest(customer_message="Refund?"), scenario_id="S-1")
    [trace] = read_traces()
    assert trace["trace_id"] == result.trace_id
    assert datetime.fromisoformat(trace["timestamp"]).tzinfo is not None
    assert trace["scenario_id"] == "S-1"
    assert trace["policy_version"] == "1.0.0"
    assert trace["model"] == "claude-haiku-5-5"
    assert trace["latency_ms"] >= 0
    assert (trace["input_tokens"], trace["output_tokens"]) == (900, 60)
    assert trace["input"]["customer_message"] == "Refund?"
    assert trace["output"] == GOOD_DECISION
    assert trace["error"] is None


def test_each_run_appends_its_own_trace(agent, read_traces):
    for _ in range(3):
        agent.handle(SupportRequest(customer_message="Hi"))
    assert len({trace["trace_id"] for trace in read_traces()}) == 3


def test_personal_data_never_reaches_the_file(agent, api, trace_file):
    api.body = api_reply({**GOOD_DECISION, "customer_reply": "We'll email ana@example.com"})
    agent.handle(
        SupportRequest(
            customer_message="I'm ana@example.com\n416-555-0199, card 4242 4242 4242 4242",
            order=OrderDetails(order_id="NL-1001"),
        )
    )
    saved = trace_file.read_text()
    for secret in ("ana@example.com", "416-555-0199", "4242"):
        assert secret not in saved
    assert "NL-1001" in saved


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("mail a.b+c@shop.co.uk now", "mail [EMAIL] now"),
        ("call +1 (416) 555-0199", "call [PHONE]"),
        ("call\n4165550199", "call\n[PHONE]"),
        ("pay 4242-4242-4242-4242", "pay [CARD]"),
        ("key sk-ant-api03-xyz_1", "key [API_KEY]"),
        ("order NL-1001 on 2027-01-08, 30 days", "order NL-1001 on 2027-01-08, 30 days"),
    ],
)
def test_sanitize(raw, clean):
    assert sanitize({"nested": [raw]}) == {"nested": [clean]}
