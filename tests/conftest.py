"""Shared fakes. The real SDK runs; only the network underneath it is replaced."""

import json

import anthropic
import httpx2
import pytest

from traceguard.agent import SupportAgent
from traceguard.policy import load_policy
from traceguard.tracing import create_tracer_provider

GOOD_DECISION = {
    "action": "approve_refund",
    "customer_reply": "Your refund is approved.",
    "policy_reference": "REFUND-01",
}


def api_reply(output, stop_reason="end_turn"):
    """Build a response body shaped like the Messages API's."""
    text = output if isinstance(output, str) else json.dumps(output)
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "test"},
            {"type": "text", "text": text},
        ],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 900, "output_tokens": 60},
    }


class FakeApi:
    """Holds the next reply and remembers every request body it was sent."""

    def __init__(self):
        self.status = 200
        self.body = api_reply(GOOD_DECISION)
        self.requests = []

    def __call__(self, request):
        self.requests.append(json.loads(request.content))
        return httpx2.Response(self.status, json=self.body)


@pytest.fixture
def api():
    return FakeApi()


@pytest.fixture
def trace_file(tmp_path):
    return tmp_path / "traces.jsonl"


@pytest.fixture
def read_traces(trace_file):
    return lambda: [json.loads(line) for line in trace_file.read_text().splitlines()]


@pytest.fixture
def agent(api, trace_file):
    client = anthropic.Anthropic(
        api_key="test-key",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(api)),
    )
    tracer = create_tracer_provider(trace_file).get_tracer("test")
    return SupportAgent(client, load_policy(), tracer)
