"""Settings live here so changing the model never means editing agent logic."""

from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = PROJECT_ROOT / "data" / "policy.json"
SCENARIOS_PATH = PROJECT_ROOT / "data" / "evals" / "scenarios.json"
TRACES_PATH = PROJECT_ROOT / "traces" / "traces.jsonl"


@dataclass(frozen=True)
class ModelConfig:
    name: str = "claude-haiku-5-5"
    # Haiku 5.5 thinks before answering, and thinking counts toward this limit.
    max_tokens: int = 4096
    # How hard the model thinks: lower is faster and cheaper.
    effort: str = "low"
    timeout_seconds: float = 60.0
