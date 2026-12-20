"""Doctor assignment: which doctor should see which patient.

    assign_doctor(patient, doctors, now, method="greedy") -> Doctor
    plan_assignment(patients, doctors, now, method="greedy") -> dict

This is load balancing on identical machines: doctors are the machines,
consults are the jobs, and the goal is the smallest makespan (the time the
last doctor finishes).

greedy        List scheduling (Graham). Doctors sit in a min heap keyed by
              the time they become free. Each patient, in the given order,
              goes to the doctor who is free soonest.
              O(n log m). Never worse than (2 - 1/m) times the optimum.

lpt           Longest processing time first. Sort the patients from the
              longest consult to the shortest, then run greedy.
              O(n log n + n log m). Never worse than (4/3 - 1/(3m)) times
              the optimum.

brute_force   Try every one of the m^n ways to give patients to doctors and
              keep the one with the smallest makespan. Exact, but only
              possible for small inputs, so it is limited to
              MAX_BRUTE_FORCE_PATIENTS patients.

For a single patient all three methods agree: sorting one patient changes
nothing, and the best place for one consult is the doctor free soonest. So
assign_doctor takes the method for the agreed signature, and plan_assignment
is where the three really differ.

Ties between doctors always go to the smaller doctor id, so results are
repeatable.
"""

from itertools import product
from typing import List

from engine import MinHeap
from shared.models import Doctor, Patient

METHODS = ("greedy", "lpt", "brute_force")
MAX_BRUTE_FORCE_PATIENTS = 10
MAX_BRUTE_FORCE_CASES = 1_000_000  # m^n assignments


def _check(doctors: List[Doctor], method: str) -> None:
    if method not in METHODS:
        raise ValueError("unknown method %r, choose one of: %s" % (method, ", ".join(METHODS)))
    if not doctors:
        raise ValueError("there must be at least one doctor")
    ids = [d.id for d in doctors]
    if len(set(ids)) != len(ids):
        raise ValueError("doctor ids must be unique")


def _greedy(patients: List[Patient], ready: dict) -> List[tuple]:
    """List scheduling. ready maps doctor id to the time that doctor can
    start. Returns (patient, doctor id, start, end) in the order assigned."""
    heap = MinHeap(([t, d] for d, t in ready.items()), key=lambda entry: (entry[0], entry[1]))
    out = []
    for p in patients:
        start, doctor_id = heap.extract_min()
        end = start + p.est_consult_mins
        out.append((p, doctor_id, start, end))
        heap.insert([end, doctor_id])
    return out


def _brute_force(patients: List[Patient], ready: dict) -> List[tuple]:
    n, m = len(patients), len(ready)
    if n > MAX_BRUTE_FORCE_PATIENTS or m ** n > MAX_BRUTE_FORCE_CASES:
        raise ValueError(
            "brute force is limited to %d patients and %d cases, got %d patients and %d doctors"
            % (MAX_BRUTE_FORCE_PATIENTS, MAX_BRUTE_FORCE_CASES, n, m)
        )
    doctor_ids = sorted(ready)
    best, best_choice = None, None
    # product walks the choices in a fixed order, and only a strictly better
    # makespan replaces the best, so the answer is always the same one.
    for choice in product(range(m), repeat=n):
        finish = [ready[d] for d in doctor_ids]
        for p, k in zip(patients, choice):
            finish[k] += p.est_consult_mins
        makespan = max(finish)
        if best is None or makespan < best:
            best, best_choice = makespan, choice
    # Rebuild the start and end times for the best choice.
    finish = {d: ready[d] for d in doctor_ids}
    out = []
    for p, k in zip(patients, best_choice):
        d = doctor_ids[k]
        start = finish[d]
        finish[d] = start + p.est_consult_mins
        out.append((p, d, start, finish[d]))
    return out


def plan_assignment(patients: List[Patient], doctors: List[Doctor], now: float, method: str = "greedy") -> dict:
    """Plan who sees whom for a batch of patients.

    The doctors are not changed. A doctor can start at max(free_at, now).
    Returns
        {"method", "makespan",
         "assignments": [{"patient_id", "doctor_id", "start", "end"}, ...]}
    with assignments listed in the order the method placed them.
    """
    _check(doctors, method)
    ready = {d.id: max(float(d.free_at), float(now)) for d in doctors}
    if method == "greedy":
        placed = _greedy(list(patients), ready)
    elif method == "lpt":
        ordered = sorted(patients, key=lambda p: (-p.est_consult_mins, p.id))
        placed = _greedy(ordered, ready)
    else:
        placed = _brute_force(list(patients), ready)

    finish = dict(ready)
    for _, d, _, end in placed:
        finish[d] = max(finish[d], end)
    return {
        "method": method,
        "makespan": max(finish.values()),
        "assignments": [
            {"patient_id": p.id, "doctor_id": d, "start": start, "end": end} for p, d, start, end in placed
        ],
    }


def makespan(patients: List[Patient], num_doctors: int, method: str) -> float:
    """Makespan of a batch on num_doctors doctors who are all free at 0.
    Used by the approximation experiment."""
    doctors = [Doctor(i, "Doctor %d" % i, "opd", i, 0.0) for i in range(1, num_doctors + 1)]
    return plan_assignment(patients, doctors, 0.0, method)["makespan"]


def assign_doctor(patient: Patient, doctors: List[Doctor], now: float, method: str = "greedy") -> Doctor:
    """Give one patient to a doctor and return that doctor.

    The chosen doctor's free_at moves to the end of this consult, so calling
    this for patient after patient builds up a greedy schedule.
    """
    plan = plan_assignment([patient], doctors, now, method)
    chosen = plan["assignments"][0]
    doctor = next(d for d in doctors if d.id == chosen["doctor_id"])
    doctor.free_at = chosen["end"]
    return doctor
