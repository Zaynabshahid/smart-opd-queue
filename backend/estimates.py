"""Estimated waiting time for every patient in a department queue."""

from typing import Dict, List

from engine.heap import MinHeap
from shared.models import Patient


def estimate_waits(
    ordered: List[Patient], doctor_free_times: List[float], now: float
) -> Dict[int, float]:
    """Minutes until each waiting patient is expected to be called.

    ordered is the queue in call order and doctor_free_times holds the moment
    each doctor of the department becomes free. The patients are handed out
    one by one to whichever doctor is free soonest, which is greedy list
    scheduling with the doctors kept in a min heap. A doctor who is already
    free, or running over time, counts as free now.

    Cost is O(n log d) for n patients and d doctors. With no doctor in the
    department nothing can be estimated and the result is empty.

    This is an estimate. A new patient with a more urgent level can still
    jump ahead, and real consults rarely match the planned length.
    """
    if not doctor_free_times:
        return {}
    doctors = MinHeap(max(t, now) for t in doctor_free_times)
    waits: Dict[int, float] = {}
    for patient in ordered:
        free = doctors.extract_min()
        waits[patient.id] = free - now
        doctors.insert(free + patient.est_consult_mins)
    return waits
