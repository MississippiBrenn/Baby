"""
Baby — Daily Signal Loop

Run this once per day. It checks the trimester,
sends heartbeat signals to each entity, and logs the day.

Usage:
    python run_day.py
"""

from datetime import datetime

from config import ENTITY_NAMES, BIRTH_DATE, TRIMESTER_3_END
from memory import get_gestation_day, get_trimester
from heartbeat import run_heartbeat
from postnatal import run_postnatal
from lifecycle import ensure_generation_transition, generation_2_day

TRIMESTER_LABELS = {
    1: "Trimester 1 — Neural architecture forming. No output expected.",
    2: "Trimester 2 — First reflexive responses. Like a fetus kicking.",
    3: "Trimester 3 — Consolidation. Character without content.",
    0: "Post-birth. The world is open.",
}


def run_day():
    day = get_gestation_day()
    trimester = get_trimester(day)

    print("=" * 50)
    print(f"  BABY — Day {day} of 270")
    print(f"  Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"  Birth: {BIRTH_DATE.isoformat()}")
    print()
    print(f"  {TRIMESTER_LABELS.get(trimester, '???')}")
    print("=" * 50)
    print()

    for name in ENTITY_NAMES:
        print(f"--- {name} ---")
        if day <= TRIMESTER_3_END:
            run_heartbeat(name)
        else:
            postnatal = run_postnatal(name, day)
            ensure_generation_transition(name)
            gen2_day = generation_2_day()
            print(f"  born: day {postnatal['born_at']}")
            print(f"  needs: " + ", ".join(f"{k}={v:.2f}" for k, v in postnatal["needs"].items()))
            print(f"  desires: {len(postnatal['desires'])} remaining")
            print(f"  generation 2: day {gen2_day} of 270")
            run_heartbeat(name, generation=2, gestation_day=gen2_day)
        print()

    print("=" * 50)
    print(f"  Day {day} complete. All five heartbeats recorded.")
    print("=" * 50)


if __name__ == "__main__":
    run_day()
