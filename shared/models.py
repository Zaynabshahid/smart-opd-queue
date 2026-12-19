"""Data classes shared by every module of the OPD queue system."""

from dataclasses import dataclass

# Triage levels set by the nurse. Lower number means more urgent.
CRITICAL = 1
FOLLOW_UP = 5
PRIORITY_LEVELS = (1, 2, 3, 4, 5)


@dataclass
class Patient:
    id: int
    token: int
    name: str
    department: str  # medicine, eye, children...
    priority: int  # 1 critical ... 5 follow up
    arrival_time: float  # minutes since OPD opened
    est_consult_mins: float


@dataclass
class Doctor:
    id: int
    name: str
    department: str
    room: int
    free_at: float  # time this doctor becomes free
