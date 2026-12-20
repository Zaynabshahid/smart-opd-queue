"""Discrete event simulation of one OPD day.

    simulate_day(strategy, num_doctors, patients) -> DayResult
    compute_metrics(result) -> dict
    run_simulation(strategy, num_doctors, num_patients, seed) -> dict

How a day runs

1. Every patient becomes an ARRIVAL (or EMERGENCY) event at their arrival time.
2. The loop takes the earliest event from the event heap and moves the clock
   to it. All events at that same minute are handled together:
     - CONSULT_END: the doctor goes back to the free doctors.
     - ARRIVAL or EMERGENCY: the patient joins the waiting queue.
3. Then, while a doctor is free and someone is waiting, the waiting queue
   (Member 1's real scheduler from make_scheduler) chooses the next patient
   and the free doctor who has been free the longest takes them. A
   CONSULT_END event is pushed for when the consult will finish.
4. No consult starts at or after closing time. Whoever is still waiting then
   is counted as left unseen. A consult that started before closing finishes.

All patients and doctors share one queue here, so the strategies can be
compared on doctors and patients alone, without department rules.

Cost: every patient causes at most two events and each heap operation is
O(log n), so a day with n patients and m doctors costs O((n + m) log n).
"""

from dataclasses import dataclass, field
from typing import Dict, List

from engine import MinHeap, make_scheduler
from shared.models import Doctor, Patient
from simulator.arrivals import OPD_CLOSE, check_positive_int, generate_day
from simulator.events import ARRIVAL, CONSULT_END, EMERGENCY, Event, EventQueue


@dataclass
class Visit:
    """What happened to one patient who was seen."""

    patient: Patient
    doctor_id: int
    start: float
    end: float

    @property
    def wait(self) -> float:
        return self.start - self.patient.arrival_time


@dataclass
class DayResult:
    strategy: str
    num_doctors: int
    close: float
    visits: List[Visit] = field(default_factory=list)  # in the order consults started
    unseen: List[Patient] = field(default_factory=list)
    busy_minutes: Dict[int, float] = field(default_factory=dict)  # doctor id -> minutes, up to closing
    log: List[tuple] = field(default_factory=list)  # (time, event name, patient id, doctor id)


def make_doctors(num_doctors: int) -> List[Doctor]:
    check_positive_int("num_doctors", num_doctors)
    return [Doctor(i, "Doctor %d" % i, "opd", i, 0.0) for i in range(1, num_doctors + 1)]


def simulate_day(strategy: str, num_doctors: int, patients: List[Patient], close: float = OPD_CLOSE) -> DayResult:
    """Run one day. strategy is any name make_scheduler accepts."""
    scheduler = make_scheduler(strategy)  # ValueError for an unknown strategy
    doctors = make_doctors(num_doctors)
    result = DayResult(strategy, num_doctors, close, busy_minutes={d.id: 0.0 for d in doctors})

    # Free doctors, the one free the longest first (ties by id).
    free = MinHeap(doctors, key=lambda d: (d.free_at, d.id))
    events = EventQueue()
    for p in patients:
        events.push(Event(p.arrival_time, EMERGENCY if getattr(p, "emergency", False) else ARRIVAL, patient=p))

    while events:
        now = events.peek().time
        while events and events.peek().time == now:
            event = events.pop()
            if event.kind == CONSULT_END:
                free.insert(event.doctor)
                result.log.append((now, event.name, event.patient.id, event.doctor.id))
            else:
                scheduler.add(event.patient)  # ValueError for a bad patient
                result.log.append((now, event.name, event.patient.id, None))

        while now < close and free and scheduler.size():
            patient = scheduler.next_patient(now)
            doctor = free.extract_min()
            end = now + patient.est_consult_mins
            doctor.free_at = end
            result.visits.append(Visit(patient, doctor.id, now, end))
            result.busy_minutes[doctor.id] += min(end, close) - now
            result.log.append((now, "consult_start", patient.id, doctor.id))
            events.push(Event(end, CONSULT_END, patient=patient, doctor=doctor))

    while scheduler.size():
        result.unseen.append(scheduler.next_patient(close))
    return result


# ----- metrics and the function the backend calls -----------------------------

METRIC_KEYS = (
    "strategy",
    "avg_wait",
    "max_wait",
    "critical_wait",
    "left_unseen",
    "doctor_utilization",
    "patients_served",
)


def _mean(values: List[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def compute_metrics(result: DayResult) -> dict:
    """The metrics of one day, with the same keys as shared.mocks.run_simulation.

    avg_wait, max_wait   minutes from arrival to consult start, patients seen
    critical_wait        average wait of level 1 patients who were seen
    left_unseen          patients still waiting when the OPD closed
    doctor_utilization   busy minutes / (doctors x opening minutes), 0 to 1
    patients_served      patients whose consult started before closing
    """
    waits = [v.wait for v in result.visits]
    critical = [v.wait for v in result.visits if v.patient.priority == 1]
    capacity = result.num_doctors * result.close
    return {
        "strategy": result.strategy,
        "avg_wait": round(_mean(waits), 2),
        "max_wait": round(max(waits, default=0.0), 2),
        "critical_wait": round(_mean(critical), 2),
        "left_unseen": len(result.unseen),
        "doctor_utilization": round(sum(result.busy_minutes.values()) / capacity, 3) if capacity else 0.0,
        "patients_served": len(result.visits),
    }


def run_simulation(strategy: str, num_doctors: int, num_patients: int, seed: int) -> dict:
    """Simulate one OPD day and return its metrics.

    The day comes from generate_day(num_patients, seed), so every strategy
    run with the same seed sees exactly the same patients. Raises ValueError
    for an unknown strategy or a bad number, which the backend turns into a
    422 answer.
    """
    check_positive_int("num_doctors", num_doctors)
    patients = generate_day(num_patients, seed)  # checks num_patients and seed
    return compute_metrics(simulate_day(strategy, num_doctors, patients))
