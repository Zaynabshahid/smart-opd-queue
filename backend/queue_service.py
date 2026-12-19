"""The live OPD queue: tokens, triage and calling the next patient.

Waiting patients are held in memory, one scheduler per department, built with
make_scheduler from the engine. Every change is written to SQLite first, so
the queue can be rebuilt after a restart.

A patient moves through these states:

    awaiting_triage  token issued, nurse has not set the level yet
    waiting          triaged, sitting in a department scheduler
    in_consult       called by a doctor
    done             the doctor moved on to the next patient

The nurse sets the triage level. The scheduler only orders the queue.
"""

import threading
from typing import Any, Dict, List, Optional

from backend.clock import Clock
from backend.config import Settings
from backend.database import Database
from backend.errors import Conflict, InvalidInput, NotFound
from backend.estimates import estimate_waits
from engine import Scheduler, make_scheduler
from shared.models import PRIORITY_LEVELS, Patient

RECENT_CALLS_SHOWN = 6
NEXT_UP_SHOWN = 5


def _round(value: float) -> float:
    return round(value, 1)


class QueueService:
    def __init__(self, db: Database, settings: Settings, clock: Optional[Clock] = None):
        self.db = db
        self.settings = settings
        self.clock = clock or Clock()
        self._lock = threading.RLock()
        self._schedulers: Dict[str, Scheduler] = {}

        db.seed_doctors()
        session = db.open_session(self.clock.now())
        self.session_id: int = session["id"]
        self._opened_at: float = session["opened_at"]
        self._restore()

    # ----- helpers ----------------------------------------------------------

    def now(self) -> float:
        """Minutes since the OPD opened."""
        return max(0.0, (self.clock.now() - self._opened_at) / 60.0)

    def _scheduler(self, department: str) -> Scheduler:
        if department not in self._schedulers:
            options = {}
            if self.settings.strategy == "priority_aging":
                options["aging_minutes"] = self.settings.aging_minutes
            self._schedulers[department] = make_scheduler(self.settings.strategy, **options)
        return self._schedulers[department]

    def _restore(self) -> None:
        """Put patients who were waiting before a restart back in their queues."""
        for row in self.db.patients_with_status(self.session_id, "waiting"):
            self._scheduler(row["department"]).add(self._as_patient(row))

    @staticmethod
    def _as_patient(row: Dict[str, Any]) -> Patient:
        return Patient(
            id=row["id"],
            token=row["token"],
            name=row["name"],
            department=row["department"],
            priority=row["priority"],
            arrival_time=row["arrival_time"],
            est_consult_mins=row["est_consult_mins"],
        )

    def departments(self) -> List[str]:
        return sorted({d["department"] for d in self.db.list_doctors()})

    def _waits_for(self, department: str, now: float) -> Dict[int, float]:
        doctors = [d for d in self.db.list_doctors() if d["department"] == department]
        ordered = self._scheduler(department).waiting()
        return estimate_waits(ordered, [d["free_at"] for d in doctors], now)

    # ----- token desk -------------------------------------------------------

    def issue_token(self, name: str, department: str, est_consult_mins: Optional[float] = None) -> dict:
        with self._lock:
            if department not in self.departments():
                raise InvalidInput(
                    "unknown department %r, choose one of: %s"
                    % (department, ", ".join(self.departments()))
                )
            if est_consult_mins is None:
                est_consult_mins = self.settings.default_consult_mins.get(
                    department, self.settings.fallback_consult_mins
                )
            row = self.db.insert_patient(
                self.session_id, name, department, self.now(), est_consult_mins
            )
            return self._patient_view(row)

    # ----- triage desk ------------------------------------------------------

    def triage(self, patient_id: int, priority: int, est_consult_mins: Optional[float] = None) -> dict:
        """Set or change the level chosen by the nurse. Allowed until the
        patient is called."""
        if priority not in PRIORITY_LEVELS:
            raise InvalidInput("priority must be 1 to 5, got %r" % (priority,))
        if est_consult_mins is not None and not est_consult_mins > 0:
            raise InvalidInput("est_consult_mins must be positive")
        with self._lock:
            row = self.db.get_patient(patient_id)
            if row is None or row["session_id"] != self.session_id:
                raise NotFound("no patient with id %d in today's session" % patient_id)
            if row["status"] not in ("awaiting_triage", "waiting"):
                raise Conflict(
                    "token %d is already %s and can no longer be triaged"
                    % (row["token"], row["status"])
                )
            est = est_consult_mins if est_consult_mins is not None else row["est_consult_mins"]
            # Save first, then change the in memory queue, which cannot fail
            # now that the values have been checked.
            self.db.set_triage(patient_id, priority, est)
            scheduler = self._scheduler(row["department"])
            if row["status"] == "waiting":
                scheduler.remove(patient_id)
            scheduler.add(self._as_patient(self.db.get_patient(patient_id)))
            return self._patient_view(self.db.get_patient(patient_id))

    # ----- doctor panel -----------------------------------------------------

    def call_next(self, doctor_id: int) -> dict:
        """The doctor presses Call next.

        The patient who was in the room, if any, is marked done. Then the
        department scheduler picks who is called. With two doctors in one
        department both draw from the same queue, so whoever is free first
        takes the next patient.
        """
        with self._lock:
            doctor = self.db.get_doctor(doctor_id)
            if doctor is None:
                raise NotFound("no doctor with id %d" % doctor_id)
            now = self.now()

            finished = None
            if doctor["current_patient_id"] is not None:
                finished = self.db.get_patient(doctor["current_patient_id"])

            patient = self._scheduler(doctor["department"]).next_patient(now)
            try:
                with self.db.transaction():
                    if finished is not None:
                        self.db.set_done(finished["id"], now)
                    if patient is None:
                        self.db.set_doctor_state(doctor_id, None, now)
                    else:
                        self.db.set_called(patient.id, doctor_id, now)
                        self.db.set_doctor_state(doctor_id, patient.id, now + patient.est_consult_mins)
            except BaseException:
                if patient is not None:  # the write failed, so put them back
                    self._scheduler(doctor["department"]).add(patient)
                raise

            called = self._patient_view(self.db.get_patient(patient.id)) if patient else None
            return {
                "doctor": self._doctor_view(self.db.get_doctor(doctor_id)),
                "patient": called,
                "finished_token": finished["token"] if finished else None,
            }

    # ----- views ------------------------------------------------------------

    def _doctor_view(self, doctor: Dict[str, Any]) -> dict:
        current = None
        if doctor["current_patient_id"] is not None:
            current = self.db.get_patient(doctor["current_patient_id"])
        return {
            "id": doctor["id"],
            "name": doctor["name"],
            "department": doctor["department"],
            "room": doctor["room"],
            "status": "busy" if current else "idle",
            "current_token": current["token"] if current else None,
            "free_at": _round(doctor["free_at"]),
        }

    def _patient_view(self, row: Dict[str, Any], waits: Optional[Dict[int, float]] = None) -> dict:
        """A patient with their live position and waiting time."""
        now = self.now()
        view = {
            "id": row["id"],
            "token": row["token"],
            "name": row["name"],
            "department": row["department"],
            "priority": row["priority"],
            "status": row["status"],
            "arrival_time": _round(row["arrival_time"]),
            "est_consult_mins": row["est_consult_mins"],
            "waited_mins": _round(max(0.0, (row["called_at"] if row["called_at"] is not None else now) - row["arrival_time"])),
            "position": None,
            "est_wait_mins": None,
            "room": None,
        }
        if row["status"] == "waiting":
            scheduler = self._scheduler(row["department"])
            ordered = scheduler.waiting()
            if waits is None:
                waits = self._waits_for(row["department"], now)
            for index, patient in enumerate(ordered):
                if patient.id == row["id"]:
                    view["position"] = index + 1
                    break
            if row["id"] in waits:
                view["est_wait_mins"] = _round(waits[row["id"]])
        if row["doctor_id"] is not None:
            doctor = self.db.get_doctor(row["doctor_id"])
            view["room"] = doctor["room"]
        return view

    def list_doctors(self) -> List[dict]:
        with self._lock:
            return [self._doctor_view(d) for d in self.db.list_doctors()]

    def patient_by_token(self, token: int) -> dict:
        with self._lock:
            row = self.db.get_patient_by_token(self.session_id, token)
            if row is None:
                raise NotFound("no token %d has been issued today" % token)
            return self._patient_view(row)

    def queue_state(self) -> dict:
        """Everything staff screens need: every waiting patient in call order
        with their estimated wait, who still needs triage, and the doctors."""
        with self._lock:
            now = self.now()
            departments: Dict[str, dict] = {}
            for department in self.departments():
                scheduler = self._scheduler(department)
                waits = self._waits_for(department, now)
                waiting = []
                for index, patient in enumerate(scheduler.waiting()):
                    waiting.append(
                        {
                            "position": index + 1,
                            "id": patient.id,
                            "token": patient.token,
                            "name": patient.name,
                            "priority": patient.priority,
                            "effective_priority": _round(scheduler.effective_priority(patient, now)),
                            "waited_mins": _round(max(0.0, now - patient.arrival_time)),
                            "est_wait_mins": _round(waits[patient.id]) if patient.id in waits else None,
                            "est_consult_mins": patient.est_consult_mins,
                        }
                    )
                departments[department] = {"count": len(waiting), "waiting": waiting}

            awaiting = [
                {
                    "id": r["id"],
                    "token": r["token"],
                    "name": r["name"],
                    "department": r["department"],
                    "waited_mins": _round(max(0.0, now - r["arrival_time"])),
                }
                for r in self.db.patients_with_status(self.session_id, "awaiting_triage")
            ]
            return {
                "now": _round(now),
                "strategy": self.settings.strategy,
                "departments": departments,
                "awaiting_triage": awaiting,
                "doctors": [self._doctor_view(d) for d in self.db.list_doctors()],
                "totals": {
                    "waiting": sum(d["count"] for d in departments.values()),
                    "awaiting_triage": len(awaiting),
                    "in_consult": self.db.count_with_status(self.session_id, "in_consult"),
                    "done": self.db.count_with_status(self.session_id, "done"),
                },
            }

    def display_state(self) -> dict:
        """What the waiting hall TV shows. Tokens only, never names."""
        with self._lock:
            now = self.now()
            rooms = []
            for doctor in self.db.list_doctors():
                view = self._doctor_view(doctor)
                rooms.append(
                    {
                        "room": view["room"],
                        "department": view["department"],
                        "doctor": view["name"],
                        "status": view["status"],
                        "token": view["current_token"],
                    }
                )
            next_up: Dict[str, list] = {}
            for department in self.departments():
                waits = self._waits_for(department, now)
                next_up[department] = [
                    {
                        "token": patient.token,
                        "est_wait_mins": _round(waits[patient.id]) if patient.id in waits else None,
                    }
                    for patient in self._scheduler(department).waiting()[:NEXT_UP_SHOWN]
                ]
            recent = []
            for row in self.db.recent_calls(self.session_id, RECENT_CALLS_SHOWN):
                doctor = self.db.get_doctor(row["doctor_id"])
                recent.append({"token": row["token"], "room": doctor["room"]})
            return {
                "now": _round(now),
                "rooms": rooms,
                "next_up": next_up,
                "recent_calls": recent,
                "awaiting_triage": self.db.count_with_status(self.session_id, "awaiting_triage"),
            }
