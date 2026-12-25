"""Execution tracing: one OpenTelemetry span per agent run, saved as one JSON line.

Text is sanitized before it is put on the span, so raw customer data never
reaches an exporter.
"""

import json
import re
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

from traceguard.config import TRACES_PATH

# Names starting with "gen_ai." and "error." follow OpenTelemetry's conventions.
MODEL = "gen_ai.request.model"
INPUT_TOKENS = "gen_ai.usage.input_tokens"
OUTPUT_TOKENS = "gen_ai.usage.output_tokens"
ERROR_TYPE = "error.type"
ERROR_MESSAGE = "traceguard.error_message"
INPUT = "traceguard.input"
OUTPUT = "traceguard.output"
STOP_REASON = "traceguard.stop_reason"
POLICY_VERSION = "traceguard.policy_version"
SCENARIO_ID = "traceguard.scenario_id"

# Order matters: card numbers go first so the phone pattern can't split them.
_REDACTIONS = [
    (re.compile(r"sk-ant-[\w-]+"), "[API_KEY]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EMAIL]"),
    (re.compile(r"(?<!\w)\d(?:[ -]?\d){12,18}(?!\w)"), "[CARD]"),
    (re.compile(r"(?<!\w)(?:\+?\d{1,3}[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\w)"), "[PHONE]"),
]


def sanitize(value: Any) -> Any:
    """Redact emails, card numbers, phone numbers and API keys, at any depth.

    This is pattern matching: it does not catch names or street addresses.
    """
    if isinstance(value, str):
        for pattern, replacement in _REDACTIONS:
            value = pattern.sub(replacement, value)
        return value
    if isinstance(value, dict):
        return {key: sanitize(item) for key, item in value.items()}
    if isinstance(value, list):
        return [sanitize(item) for item in value]
    return value


def _parse_json(text: str | None) -> Any:
    """Return parsed JSON, or the text itself when the model sent invalid JSON."""
    if text is None:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def sanitized_json(text: str) -> str:
    """Sanitize text that is probably JSON. Parsing first keeps it valid."""
    return json.dumps(sanitize(_parse_json(text)), ensure_ascii=False)


def span_to_record(span: ReadableSpan) -> dict[str, Any]:
    """Flatten a span into the simple record that Day 2 will read."""
    attributes = span.attributes or {}
    error = None
    if ERROR_TYPE in attributes:
        error = {"type": attributes[ERROR_TYPE], "message": attributes.get(ERROR_MESSAGE)}
    started = datetime.fromtimestamp(span.start_time / 1e9, tz=timezone.utc)
    return {
        "trace_id": format(span.context.trace_id, "032x"),
        "timestamp": started.isoformat(),
        "scenario_id": attributes.get(SCENARIO_ID),
        "policy_version": attributes.get(POLICY_VERSION),
        "model": attributes.get(MODEL),
        "latency_ms": round((span.end_time - span.start_time) / 1e6, 1),
        "input_tokens": attributes.get(INPUT_TOKENS),
        "output_tokens": attributes.get(OUTPUT_TOKENS),
        "stop_reason": attributes.get(STOP_REASON),
        "input": _parse_json(attributes.get(INPUT)),
        "output": _parse_json(attributes.get(OUTPUT)),
        "error": error,
    }


class JsonlSpanExporter(SpanExporter):
    """Appends each finished span to a local file, one JSON object per line."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                for span in spans:
                    file.write(json.dumps(span_to_record(span), ensure_ascii=False) + "\n")
        except OSError:
            return SpanExportResult.FAILURE
        return SpanExportResult.SUCCESS


def create_tracer_provider(path: Path = TRACES_PATH) -> TracerProvider:
    """Build a private provider.

    It is deliberately not registered globally: the Anthropic SDK also emits
    OpenTelemetry spans, and those would otherwise land in our trace file.
    """
    provider = TracerProvider(resource=Resource.create({"service.name": "traceguard"}))
    provider.add_span_processor(SimpleSpanProcessor(JsonlSpanExporter(path)))
    return provider
