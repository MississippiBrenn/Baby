"""Postnatal needs, desires, and caregiver responses.

A need and a desire are deliberately separate:
- a need is an internal state (hunger, fatigue, heldness, safety)
- a desire is an expression triggered when a need crosses a threshold
- a caregiver action answers a desire and updates the need

This module is model-free: it is a real state machine, not a prompt pretending
that a desire was answered.
"""

import json
from datetime import datetime
from pathlib import Path

from config import ENTITIES_DIR
from development import load_state as load_development_state
from memory import write_episodic

NEED_KEYS = ("hunger", "fatigue", "heldness", "safety")
DESIRE_THRESHOLDS = {
    "hunger": 0.60,
    "fatigue": 0.60,
    "heldness": 0.55,
    "safety": 0.55,
}


def _state_path(entity: str) -> Path:
    path = ENTITIES_DIR / entity / "memory" / "postnatal.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def default_state(entity: str) -> dict:
    return {
        "entity": entity,
        "born_at": None,
        "birth_snapshot": None,
        "needs": {
            "hunger": 0.20,
            "fatigue": 0.15,
            "heldness": 0.85,
            "safety": 0.85,
        },
        "desires": [],
        "last_care": {},
        "care_counts": {"feed": 0, "hold": 0, "sleep": 0, "comfort": 0},
        "answer_count": 0,
        "sessions": 0,
        "desire_history": [],
        "recurring_desires": {},
        "unmet_desires": [],
    }


def load_state(entity: str) -> dict:
    path = _state_path(entity)
    if not path.exists():
        return default_state(entity)
    state = json.loads(path.read_text())
    base = default_state(entity)
    base.update(state)
    base["needs"] = {**base["needs"], **state.get("needs", {})}
    base["care_counts"] = {**base["care_counts"], **state.get("care_counts", {})}
    return base


def save_state(entity: str, state: dict) -> Path:
    path = _state_path(entity)
    path.write_text(json.dumps(state, indent=2))
    return path


def decay(state: dict) -> dict:
    """Advance needs one postnatal session.

    Heldness is a comfort reserve: it rises when held and falls over time when
    holding is absent. It never represents a literal physical measurement.
    Hunger rises, fatigue rises, and safety drifts toward a neutral baseline.
    """
    needs = state["needs"]
    needs["hunger"] = min(1.0, needs["hunger"] + 0.18)
    needs["fatigue"] = min(1.0, needs["fatigue"] + 0.14)
    needs["heldness"] = max(0.0, needs["heldness"] - 0.10)
    needs["safety"] = needs["safety"] + (0.75 - needs["safety"]) * 0.08
    return needs


def _desire_for(name: str, needs: dict) -> dict | None:
    value = needs[name]
    threshold = DESIRE_THRESHOLDS[name]
    if name == "heldness" or name == "safety":
        active = value < threshold
    else:
        active = value >= threshold
    if not active:
        return None

    actions = {
        "hunger": "feed",
        "fatigue": "sleep",
        "heldness": "hold",
        "safety": "comfort",
    }
    return {
        "need": name,
        "action": actions[name],
        "level": round(value, 4),
        "threshold": threshold,
    }


def find_desires(state: dict) -> list[dict]:
    return [d for d in (
        _desire_for(name, state["needs"]) for name in NEED_KEYS
    ) if d is not None]


def apply_care(state: dict, action: str) -> dict:
    """Apply one caregiver action and return its satisfaction result."""
    needs = state["needs"]
    now = datetime.now().isoformat()
    before = dict(needs)

    if action == "feed":
        needs["hunger"] = max(0.0, needs["hunger"] - 0.75)
    elif action == "hold":
        needs["heldness"] = min(1.0, needs["heldness"] + 0.55)
        needs["safety"] = min(1.0, needs["safety"] + 0.20)
    elif action == "sleep":
        needs["fatigue"] = max(0.0, needs["fatigue"] - 0.80)
    elif action == "comfort":
        needs["safety"] = min(1.0, needs["safety"] + 0.55)
        needs["heldness"] = min(1.0, needs["heldness"] + 0.15)
    else:
        raise ValueError(f"Unknown caregiver action: {action}")

    state["care_counts"][action] = state["care_counts"].get(action, 0) + 1
    state["last_care"][action] = now
    return {
        "action": action,
        "before": before,
        "after": dict(needs),
        "satisfaction": round(sum(abs(needs[k] - before[k]) for k in NEED_KEYS), 4),
        "timestamp": now,
    }


def answer_all_desires(state: dict) -> tuple[list[dict], list[dict]]:
    """A caregiver loop that answers every currently active desire."""
    desires = find_desires(state)
    answered = []
    actions_seen = set()
    for desire in desires:
        action = desire["action"]
        if action not in actions_seen:
            answered.append({**apply_care(state, action), "desire": desire})
            actions_seen.add(action)
    state["answer_count"] += len(answered)
    state["desires"] = find_desires(state)
    for desire in desires:
        key = desire["need"]
        state["recurring_desires"][key] = state["recurring_desires"].get(key, 0) + 1
    state["desire_history"].append({
        "timestamp": datetime.now().isoformat(),
        "desires": desires,
        "answered_actions": [response["action"] for response in answered],
        "remaining": state["desires"],
    })
    state["desire_history"] = state["desire_history"][-365:]
    return answered, state["desires"]


def run_postnatal(entity: str, gestation_day: int) -> dict:
    """Run one postnatal session: decay, express, respond, and remember."""
    state = load_state(entity)
    if state["born_at"] is None:
        state["born_at"] = gestation_day
        state["birth_snapshot"] = json.loads(json.dumps(load_development_state(entity)))

    decay(state)
    desires_before = find_desires(state)
    answered, desires_after = answer_all_desires(state)
    state["sessions"] += 1

    write_episodic(
        entity=entity,
        content={
            "type": "postnatal_care",
            "gestation_day_at_birth": state["born_at"],
            "needs": dict(state["needs"]),
            "desires_before": desires_before,
            "care_responses": answered,
            "desires_remaining": desires_after,
            "care_counts": dict(state["care_counts"]),
        },
        tags=["postnatal", "desires", "care", f"day_{gestation_day}"],
    )
    save_state(entity, state)
    return state
