import anthropic
import pytest

from tests.conftest import GOOD_DECISION, api_reply
from traceguard.agent import AgentError
from traceguard.models import Action, SupportRequest
from traceguard.scenarios import load_scenarios

REQUEST = SupportRequest(customer_message="I'd like a refund.")


def test_valid_reply_becomes_a_typed_decision(agent):
    decision = agent.handle(REQUEST).decision
    assert decision.action is Action.APPROVE_REFUND
    assert decision.policy_reference == "REFUND-01"


def test_request_uses_the_configured_model_and_a_schema(agent, api):
    agent.handle(REQUEST)
    sent = api.requests[0]
    assert sent["model"] == "claude-haiku-5-5"
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert "temperature" not in sent  # Haiku 5.5 rejects non-default values
    assert '"window_days": 30' in sent["system"]


def test_scenario_labels_never_reach_the_model(agent, api):
    agent.handle(REQUEST)
    baseline = api.requests.pop()
    for scenario in load_scenarios():
        agent.handle(scenario.input, scenario_id=scenario.id)
        sent = api.requests.pop()
        assert sent["messages"] == [
            {"role": "user", "content": scenario.input.model_dump_json()}
        ]
        # Nothing else in the request may vary by scenario.
        sent.pop("messages")
        assert sent == {k: v for k, v in baseline.items() if k != "messages"}


@pytest.mark.parametrize(
    "output",
    [
        "this is not JSON",
        {"action": "approve_refund"},
        {**GOOD_DECISION, "action": "give_free_stuff"},
        {**GOOD_DECISION, "customer_reply": ""},
        {**GOOD_DECISION, "policy_reference": "MADE-UP-99"},
    ],
    ids=["not-json", "missing-fields", "unknown-action", "empty-reply", "invented-policy"],
)
def test_bad_output_is_rejected_but_still_traced(agent, api, read_traces, output):
    api.body = api_reply(output)
    with pytest.raises(AgentError):
        agent.handle(REQUEST)
    [trace] = read_traces()
    assert trace["error"]["type"] == "AgentError"
    assert trace["output"] == output
    assert trace["output_tokens"] == 60


@pytest.mark.parametrize("stop_reason", ["max_tokens", "refusal"])
def test_unfinished_replies_are_rejected(agent, api, stop_reason):
    api.body = api_reply(GOOD_DECISION, stop_reason=stop_reason)
    with pytest.raises(AgentError, match=stop_reason):
        agent.handle(REQUEST)


def test_api_errors_are_traced_and_raised(agent, api, read_traces):
    api.status = 401
    api.body = {
        "type": "error",
        "error": {"type": "authentication_error", "message": "bad key sk-ant-abc123"},
    }
    with pytest.raises(anthropic.AuthenticationError):
        agent.handle(REQUEST)
    [trace] = read_traces()
    assert trace["error"]["type"] == "AuthenticationError"
    assert "sk-ant-abc123" not in str(trace)
    assert trace["output"] is None
