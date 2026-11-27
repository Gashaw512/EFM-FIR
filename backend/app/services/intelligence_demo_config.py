"""Load non-secret, synthetic demonstration configuration from one JSON file."""
import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def get_demo_config() -> dict:
    path = Path(__file__).resolve().parents[1] / "config" / "intelligence_demo.json"
    with path.open(encoding="utf-8") as source:
        config = json.load(source)
    required = {"dataset", "suggested_questions", "departments", "priorities", "coordination_statuses", "report_types", "assistant_instructions"}
    if set(config) != required:
        raise RuntimeError("Synthetic intelligence configuration has an invalid shape")
    return config
