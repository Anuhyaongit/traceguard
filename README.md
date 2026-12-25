# TraceGuard

TraceGuard turns an AI agent's mistakes into automated tests. If a support bot
approves a refund after the deadline, TraceGuard will record what happened, check it
against company policy, and create a test that catches the same mistake before the
next release.

**Status: Day 1.** The support agent, business policy, evaluation scenarios and
tracing work. The evaluator, regression test generator and GitHub Actions workflow
are not built yet.

## How it works today

```
customer message + order record
        |
        v
  support agent  <---- data/policy.json
  (Claude Haiku 5.5)
        |
        +--> validated decision: action, customer_reply, policy_reference
        |
        +--> sanitized trace: traces/traces.jsonl
```

## Setup

Needs Python 3.11 or newer (check with `python3 --version`).

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Add your API key

Only live calls need a key. The offline tests don't.

1. Create a key in the [Claude Console](https://platform.claude.com/).
2. Run `cp .env.example .env`.
3. Open `.env` in your editor and paste the key after `ANTHROPIC_API_KEY=`.

`.env` is ignored by Git. Never paste the key into code, a commit or a chat.

## Usage

```bash
# Ask a question with order details
python -m traceguard.cli "Can I return this kettle?" --order-id NL-1 --item Kettle \
    --status delivered --days-since-delivery 31

# Run one evaluation scenario (its expected answer is never sent to the agent)
python -m traceguard.cli --scenario REFUND-DAY-31
```

## Tests

```bash
pytest               # offline: free, needs no key
pytest -m live -s    # one real API call
```

## Design notes

- **The refund window counts from delivery** and includes day 30.
- **The order record is trusted; the customer's message is not.**
- **Bad outputs are rejected but still traced**, because failures are the input to
  the next stage.
- **Redaction is pattern-based.** It covers emails, phone numbers, card numbers and
  API keys. It does not catch names or street addresses, so use fictional data only.
