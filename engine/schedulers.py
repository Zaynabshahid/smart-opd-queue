"""Scheduling strategies that decide which waiting patient is called next.

Every strategy is a Scheduler that keeps its waiting patients in a binary
min heap. A strategy only differs in the sort key it gives each patient, so
adding a new rule is a matter of writing one small method.

    make_scheduler(strategy) -> Scheduler
    Scheduler.add(patient)
    Scheduler.next_patient(now) -> Patient or None
    Scheduler.size() -> int

The nurse decides the triage level. Nothing here judges how sick a patient
is, the strategies only order the queue.

Strategy        sort key (smaller goes first)           goal
--------------  --------------------------------------  --------------------------
fcfs            arrival                                 fairness by arrival
sjf             consult time                            lowest average wait
priority        triage level, then arrival              serve urgent cases first
priority_aging  triage level + arrival / aging minutes  urgent first, nobody starves
smith           consult time / weight                   lowest weighted wait

Every key ends with (arrival, patient id) so ties are broken the same way
each time and runs are repeatable.
"""

import math
from typing import Dict, List, Optional

from engine.heap import MinHeap
from shared.models import PRIORITY_LEVELS, Patient

# Importance given to each triage level by Smith's rule. Doubling per level
# means one critical patient outweighs sixteen follow ups.
PRIORITY_WEIGHTS: Dict[int, float] = {1: 16.0, 2: 8.0, 3: 4.0, 4: 2.0, 5: 1.0}

# A patient gains one triage level for every this many minutes of waiting.
DEFAULT_AGING_MINUTES = 30.0


class Scheduler:
    """Base class. Subclasses only provide sort_key."""

    name = "base"

    def __init__(self) -> None:
        self._heap = MinHeap(key=self.sort_key, ident=lambda p: p.id)

    def sort_key(self, patient: Patient) -> tuple:
        raise NotImplementedError

    # ----- the agreed interface ------------------------------------------

    def add(self, patient: Patient) -> None:
        self._validate(patient)
        self._heap.insert(patient)

    def next_patient(self, now: float) -> Optional[Patient]:
        """Remove and return the patient who should be seen next.

        now is part of the agreed interface. All five strategies order
        patients by a key that does not change with time (see
        PriorityAgingScheduler for why that holds even with aging), so the
        value is not needed to pick the winner.
        """
        if not self._heap:
            return None
        return self._heap.extract_min()

    def size(self) -> int:
        return len(self._heap)

    # ----- extras used by the backend ------------------------------------

    def peek(self) -> Optional[Patient]:
        """Who would be called next, without removing them."""
        return self._heap.peek() if self._heap else None

    def remove(self, patient_id: int) -> Optional[Patient]:
        """Take a patient out of the queue, for example if they leave."""
        if patient_id not in self._heap:
            return None
        return self._heap.remove(patient_id)

    def waiting(self) -> List[Patient]:
        """Everyone in the queue in the order they will be called."""
        return self._heap.sorted_items()

    def effective_priority(self, patient: Patient, now: float) -> float:
        """Triage level as the strategy sees it at time now."""
        return float(patient.priority)

    def __contains__(self, patient_id: int) -> bool:
        return patient_id in self._heap

    def __len__(self) -> int:
        return len(self._heap)

    @staticmethod
    def _validate(patient: Patient) -> None:
        if patient.priority not in PRIORITY_LEVELS:
            raise ValueError("priority must be 1 to 5, got %r" % (patient.priority,))
        if not (math.isfinite(patient.est_consult_mins) and patient.est_consult_mins > 0):
            raise ValueError("est_consult_mins must be a positive number")
        if not math.isfinite(patient.arrival_time):
            raise ValueError("arrival_time must be a finite number")


class FCFSScheduler(Scheduler):
    """First come first served: the earliest arrival goes first."""

    name = "fcfs"

    def sort_key(self, p: Patient) -> tuple:
        return (p.arrival_time, p.id)


class SJFScheduler(Scheduler):
    """Shortest job first: the shortest expected consult goes first.

    Among all orders of a fixed set of patients this gives the smallest
    average waiting time. Swapping a longer consult that sits in front of a
    shorter one never makes the total wait larger, so any order that is not
    sorted by length can be improved. Its weakness is that a long consult
    can be pushed back again and again.
    """

    name = "sjf"

    def sort_key(self, p: Patient) -> tuple:
        return (p.est_consult_mins, p.arrival_time, p.id)


class PriorityScheduler(Scheduler):
    """Triage level first (1 is most urgent), ties go to the earlier arrival."""

    name = "priority"

    def sort_key(self, p: Patient) -> tuple:
        return (p.priority, p.arrival_time, p.id)


class PriorityAgingScheduler(Scheduler):
    """Priority scheduling where waiting makes a patient more urgent.

        effective priority = priority - waited minutes / aging_minutes

    With the default of 30 minutes, a patient gains one level every half
    hour, so a follow up (5) waiting two hours ranks like a critical case (1).

    The effective priority changes every minute, so it looks as if a heap
    would need re-keying all the time. It does not. With waited = now -
    arrival,

        effective = priority - (now - arrival) / A
                  = (priority + arrival / A) - now / A

    and now / A is the same for every patient. Ordering by effective
    priority at any moment is therefore the same as ordering by the fixed
    key  priority + arrival / A,  computed once when the patient is added.
    Insert and extract stay O(log n) and no work is done as time passes.

    No starvation: a patient with level p can only be overtaken by a later
    arrival with level q while  arrival gap < (p - q) * A. The gap is at
    most (p - 1) * A minutes, so only people who arrive inside that window
    can ever go ahead. For a follow up with the default setting that is two
    hours. Constant new arrivals can no longer keep someone waiting for ever.
    """

    name = "priority_aging"

    def __init__(self, aging_minutes: float = DEFAULT_AGING_MINUTES) -> None:
        if not aging_minutes > 0:
            raise ValueError("aging_minutes must be positive")
        self.aging_minutes = float(aging_minutes)
        super().__init__()

    def sort_key(self, p: Patient) -> tuple:
        return (p.priority + p.arrival_time / self.aging_minutes, p.arrival_time, p.id)

    def effective_priority(self, patient: Patient, now: float) -> float:
        waited = max(0.0, now - patient.arrival_time)
        return patient.priority - waited / self.aging_minutes


class SmithScheduler(Scheduler):
    """Smith's rule: order by consult time divided by weight, smallest first.

    Weight comes from the triage level (see PRIORITY_WEIGHTS). Among all
    orders this minimises the total of weight times waiting time. The proof
    is an exchange argument: if two neighbours a then b have
    time_a / weight_a > time_b / weight_b, swapping them lowers the cost,
    so an optimal order has to be sorted by this ratio.

    The key is time / weight and not weight / time on purpose. It never
    divides by the consult time, so a zero or tiny estimate cannot cause a
    division error.
    """

    name = "smith"

    def __init__(self, weights: Optional[Dict[int, float]] = None) -> None:
        self.weights = dict(PRIORITY_WEIGHTS if weights is None else weights)
        for level in PRIORITY_LEVELS:
            if not self.weights.get(level, 0) > 0:
                raise ValueError("weights needs a positive value for level %d" % level)
        super().__init__()

    def sort_key(self, p: Patient) -> tuple:
        return (p.est_consult_mins / self.weights[p.priority], p.priority, p.arrival_time, p.id)


_STRATEGIES = {
    cls.name: cls
    for cls in (
        FCFSScheduler,
        SJFScheduler,
        PriorityScheduler,
        PriorityAgingScheduler,
        SmithScheduler,
    )
}

STRATEGIES = tuple(_STRATEGIES)


def make_scheduler(strategy: str, **options) -> Scheduler:
    """Build a scheduler by name.

    strategy is one of fcfs, sjf, priority, priority_aging, smith.
    Options are passed on to the strategy, for example
    make_scheduler("priority_aging", aging_minutes=20).
    """
    try:
        cls = _STRATEGIES[strategy]
    except (KeyError, TypeError):
        raise ValueError(
            "unknown strategy %r, choose one of: %s" % (strategy, ", ".join(STRATEGIES))
        ) from None
    return cls(**options)
