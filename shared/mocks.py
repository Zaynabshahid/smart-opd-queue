"""Simple stand-ins so no member is blocked by another member's module.

Every function here has the same name and signature as the real one, so
switching is a one line import change:

    from shared.mocks import make_scheduler          # mock
    from engine import make_scheduler                # real

The results returned here are fixed or trivial on purpose. They only
keep the shape of the real answers.
"""

import random

from shared.models import Doctor, Patient


class MockFCFSScheduler:
    """First come first served on a plain list. Slow but obviously correct."""

    def __init__(self):
        self._items = []

    def add(self, patient: Patient) -> None:
        self._items.append(patient)

    def next_patient(self, now: float):
        if not self._items:
            return None
        best = min(range(len(self._items)), key=lambda i: self._items[i].arrival_time)
        return self._items.pop(best)

    def size(self) -> int:
        return len(self._items)


def make_scheduler(strategy: str = "fcfs") -> MockFCFSScheduler:
    return MockFCFSScheduler()


def assign_doctor(patient: Patient, doctors: list, now: float, method: str = "greedy") -> Doctor:
    return random.choice(doctors)


def run_simulation(strategy: str, num_doctors: int, num_patients: int, seed: int) -> dict:
    return {
        "strategy": strategy,
        "avg_wait": 42.5,
        "max_wait": 131.0,
        "critical_wait": 6.4,
        "left_unseen": 9,
        "doctor_utilization": 0.87,
        "patients_served": max(0, num_patients - 9),
    }


def find_bottleneck(stages: list, edges: list) -> dict:
    """stages are {"name", "capacity"} dicts in patients per hour and edges
    are [from, to] pairs. The fake answer simply names the stage with the
    smallest capacity and the edges that leave it."""
    inner = [s for s in stages if s["name"] not in ("Entry", "Exit")]
    narrowest = min(inner, key=lambda s: s["capacity"])
    cut = [[a, b] for a, b in edges if a == narrowest["name"]]
    return {"max_flow": int(narrowest["capacity"]), "cut_edges": cut}


def plan_followups(requests: list, free_slots: list, method: str = "greedy") -> list:
    """First fit placement. requests carry an id and a duration in minutes,
    free_slots are [start, end] pairs."""
    cursors = [float(s[0]) for s in free_slots]
    bookings = []
    for req in requests:
        for i, slot in enumerate(free_slots):
            start = cursors[i]
            end = start + float(req["duration"])
            if end <= float(slot[1]):
                bookings.append({"request_id": req["id"], "start": start, "end": end})
                cursors[i] = end
                break
    return bookings
