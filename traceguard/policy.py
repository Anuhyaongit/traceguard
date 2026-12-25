"""Loads and validates the business policy."""

import json
from pathlib import Path
from typing import Any

from pydantic import Field

from traceguard.config import POLICY_PATH
from traceguard.models import StrictModel


class PolicyRule(StrictModel):
    id: str
    title: str
    rule: str
    # Values Day 2 code can check directly, such as {"window_days": 30}.
    parameters: dict[str, Any] = Field(default_factory=dict)


class Policy(StrictModel):
    company: str
    version: str
    rules: list[PolicyRule]

    def rule_ids(self) -> set[str]:
        return {rule.id for rule in self.rules}


def load_policy(path: Path = POLICY_PATH) -> Policy:
    return Policy.model_validate(json.loads(path.read_text(encoding="utf-8")))
