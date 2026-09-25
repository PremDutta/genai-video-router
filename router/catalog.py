"""Loads models.json into plain Python objects.

The catalog is the single source of truth. Adding a model or a fallback
endpoint is a config change, not a code change.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Endpoint:
    id: str
    provider: str
    priority: int
    cost_per_second_usd: float
    limits: dict = field(default_factory=dict)  # endpoint-specific caps, e.g. shorter max duration


@dataclass
class Model:
    id: str
    name: str
    min_plan: str
    capabilities: dict
    endpoints: list


@dataclass
class Catalog:
    plans: list
    models: list

    def model(self, model_id):
        for m in self.models:
            if m.id == model_id:
                return m
        raise KeyError(f"Unknown model: {model_id}")

    def plan_rank(self, plan):
        return self.plans.index(plan)


def load_catalog(path=None):
    path = Path(path or Path(__file__).parent.parent / "models.json")
    raw = json.loads(path.read_text())
    models = [
        Model(
            id=m["id"],
            name=m["name"],
            min_plan=m["min_plan"],
            capabilities=m["capabilities"],
            endpoints=[Endpoint(**e) for e in m["endpoints"]],
        )
        for m in raw["models"]
    ]
    return Catalog(plans=raw["plans"], models=models)
