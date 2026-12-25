"""Command line entry point: python -m traceguard.cli --help"""

import argparse
import os
import sys

import anthropic
from dotenv import load_dotenv
from pydantic import ValidationError

from traceguard.agent import AgentError, SupportAgent
from traceguard.config import PROJECT_ROOT, ModelConfig
from traceguard.models import OrderDetails, SupportRequest
from traceguard.policy import load_policy
from traceguard.scenarios import get_scenario
from traceguard.tracing import create_tracer_provider


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="traceguard", description="Ask the support agent.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("message", nargs="?", help="the customer's question, in quotes")
    source.add_argument("--scenario", metavar="ID", help="run one scenario from scenarios.json")
    order = parser.add_argument_group("order details (optional, used with a message)")
    order.add_argument("--order-id")
    order.add_argument("--item")
    order.add_argument("--status")
    order.add_argument("--days-since-delivery", type=int)
    order.add_argument("--carrier-estimated-delivery", metavar="DATE")
    return parser


def build_request(args: argparse.Namespace) -> SupportRequest:
    if args.scenario:
        return get_scenario(args.scenario).input  # only the input, never the label
    fields = {name: getattr(args, name) for name in OrderDetails.model_fields}
    has_order = any(value is not None for value in fields.values())
    return SupportRequest(
        customer_message=args.message, order=OrderDetails(**fields) if has_order else None
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        request = build_request(args)
    except KeyError as error:
        print(error.args[0], file=sys.stderr)
        return 2
    except ValidationError as error:
        print(f"Invalid request: {error.errors()[0]['msg']}", file=sys.stderr)
        return 2

    load_dotenv(PROJECT_ROOT / ".env")
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. See 'Add your API key' in README.md.", file=sys.stderr)
        return 2

    config = ModelConfig()
    provider = create_tracer_provider()
    client = anthropic.Anthropic(timeout=config.timeout_seconds)
    agent = SupportAgent(client, load_policy(), provider.get_tracer("traceguard"), config)
    try:
        result = agent.handle(request, scenario_id=args.scenario)
    except (AgentError, anthropic.AnthropicError) as error:
        print(f"Agent failed ({type(error).__name__}). Details are in traces/.", file=sys.stderr)
        return 1
    finally:
        provider.shutdown()

    print(result.decision.model_dump_json(indent=2))
    print(f"trace_id: {result.trace_id}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
