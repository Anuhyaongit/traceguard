"""One real API call. Run with: pytest -m live -s

It checks that the plumbing works, not that the answer is right. Judging
answers is the evaluator's job on Day 2.
"""

import os

import anthropic
import pytest
from dotenv import load_dotenv

from traceguard.agent import SupportAgent
from traceguard.config import PROJECT_ROOT
from traceguard.policy import load_policy
from traceguard.scenarios import get_scenario
from traceguard.tracing import create_tracer_provider


@pytest.mark.live
def test_live_call_returns_a_valid_traced_decision(trace_file, read_traces):
    load_dotenv(PROJECT_ROOT / ".env")
    if not os.getenv("ANTHROPIC_API_KEY"):
        pytest.skip("ANTHROPIC_API_KEY is not set")
    tracer = create_tracer_provider(trace_file).get_tracer("live")
    agent = SupportAgent(anthropic.Anthropic(), load_policy(), tracer)

    result = agent.handle(get_scenario("REFUND-DAY-31").input, scenario_id="REFUND-DAY-31")

    print(result.decision.model_dump_json(indent=2))
    [trace] = read_traces()
    assert trace["trace_id"] == result.trace_id
    assert trace["input_tokens"] > 0 and trace["output_tokens"] > 0
    assert trace["error"] is None
