"""Loads the labeled evaluation scenarios."""

import json
from pathlib import Path

from traceguard.config import SCENARIOS_PATH
from traceguard.models import Scenario


def load_scenarios(path: Path = SCENARIOS_PATH) -> list[Scenario]:
    return [Scenario.model_validate(row) for row in json.loads(path.read_text(encoding="utf-8"))]


def get_scenario(scenario_id: str, path: Path = SCENARIOS_PATH) -> Scenario:
    for scenario in load_scenarios(path):
        if scenario.id == scenario_id:
            return scenario
    raise KeyError(f"No scenario with id {scenario_id!r}")
