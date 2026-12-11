"""Lifecycle state for generation transitions.

Generation 1 begins at conception and ends at the birth snapshot. Generation 2
starts a fresh 270-day gestation at the same birth boundary, using separate
memory and developmental state so neither generation contaminates the other.
"""

import json
from datetime import date
from pathlib import Path

from config import BIRTH_DATE, ENTITIES_DIR, TRIMESTER_3_END


def lifecycle_path(entity: str) -> Path:
    path = ENTITIES_DIR / entity / "memory" / "lifecycle.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def default_lifecycle(entity: str) -> dict:
    return {
        "entity": entity,
        "generation_1": {"status": "gestating", "started": "2026-03-18"},
        "generation_2": {"status": "not-started", "started": None},
    }


def load_lifecycle(entity: str) -> dict:
    path = lifecycle_path(entity)
    if not path.exists():
        return default_lifecycle(entity)
    state = json.loads(path.read_text())
    base = default_lifecycle(entity)
    base.update(state)
    return base


def save_lifecycle(entity: str, state: dict) -> dict:
    lifecycle_path(entity).write_text(json.dumps(state, indent=2))
    return state


def ensure_generation_transition(entity: str, today: date = None) -> dict:
    today = today or date.today()
    state = load_lifecycle(entity)

    if today >= BIRTH_DATE:
        state["generation_1"]["status"] = "born"
        if state["generation_1"].get("birth_date") is None:
            state["generation_1"]["birth_date"] = BIRTH_DATE.isoformat()

        if state["generation_2"]["status"] == "not-started":
            state["generation_2"] = {
                "status": "gestating",
                "started": BIRTH_DATE.isoformat(),
                "window_days": TRIMESTER_3_END,
            }

    return save_lifecycle(entity, state)


def generation_2_day(today: date = None) -> int:
    today = today or date.today()
    if today < BIRTH_DATE:
        return 0
    return max(1, (today - BIRTH_DATE).days + 1)
