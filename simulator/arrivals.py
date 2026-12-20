"""Arrival generator: one realistic OPD day of patients.

A government OPD opens at 8:00. Most people come early to get a low token
number, so the day has a heavy morning rush and then thins out. The last
token is given at 12:00 and the doors close at 14:00.

    generate_day(num_patients, seed) -> list of SimPatient, sorted by arrival

Times are minutes since the OPD opened (0 is 8:00). Every random number
comes from one random.Random(seed), so the same seed always gives the same
day. That is what lets all five strategies be tested on exactly the same
patients.
"""

import random
from dataclasses import dataclass
from typing import List

from shared.models import Patient

OPD_OPEN = 0.0  # 8:00
LAST_TOKEN = 240.0  # 12:00, no new tokens after this
OPD_CLOSE = 360.0  # 14:00, no consult starts after this

# How busy each part of the morning is: (start, end, relative arrival rate).
# The rush from 8:30 to 10:30 gets five times the arrivals per minute of the
# last half hour before the token counter closes.
ARRIVAL_RATE = [
    (0.0, 30.0, 2.0),  # 8:00 to 8:30, people still coming in
    (30.0, 150.0, 5.0),  # 8:30 to 10:30, the morning rush
    (150.0, 210.0, 2.5),  # 10:30 to 11:30
    (210.0, 240.0, 1.0),  # 11:30 to 12:00
]

# Share of patients at each triage level (1 critical ... 5 follow up).
PRIORITY_MIX = {1: 0.05, 2: 0.10, 3: 0.30, 4: 0.30, 5: 0.25}

# Average consult minutes per level. More urgent cases take longer.
CONSULT_MEAN = {1: 18.0, 2: 14.0, 3: 10.0, 4: 8.0, 5: 6.0}
CONSULT_SPREAD = 0.3  # standard deviation as a share of the mean
CONSULT_MIN = 2.0
CONSULT_MAX = 45.0

# Share of critical (level 1) patients who come in as emergencies, for
# example brought straight from the gate, instead of through the token desk.
EMERGENCY_SHARE = 0.5

# Same department names as the backend, with a rough share of patients.
DEPARTMENTS = {"medicine": 0.40, "children": 0.25, "eye": 0.20, "gynaecology": 0.15}


@dataclass
class SimPatient(Patient):
    """A Patient with one extra flag used only by the simulator."""

    emergency: bool = False


def check_positive_int(name: str, value) -> int:
    """Raise ValueError unless value is a whole number of at least 1."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("%s must be a whole number, got %r" % (name, value))
    if value < 1:
        raise ValueError("%s must be at least 1, got %d" % (name, value))
    return value


def check_seed(seed) -> int:
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be a whole number, got %r" % (seed,))
    return seed


def _arrival_time(rng: random.Random) -> float:
    """Pick a part of the morning in proportion to how many people arrive
    in it (rate times length), then a uniform minute inside that part."""
    weights = [(end - start) * rate for start, end, rate in ARRIVAL_RATE]
    start, end, _ = rng.choices(ARRIVAL_RATE, weights=weights)[0]
    return rng.uniform(start, end)


def _consult_minutes(rng: random.Random, priority: int) -> float:
    mean = CONSULT_MEAN[priority]
    value = rng.gauss(mean, mean * CONSULT_SPREAD)
    return round(min(CONSULT_MAX, max(CONSULT_MIN, value)), 1)


def generate_day(num_patients: int, seed: int) -> List[SimPatient]:
    """num_patients patients for one OPD day, sorted by arrival time.

    Ids and token numbers are 1, 2, 3 ... in order of arrival.
    """
    check_positive_int("num_patients", num_patients)
    check_seed(seed)
    rng = random.Random(seed)
    levels = list(PRIORITY_MIX)
    level_weights = [PRIORITY_MIX[p] for p in levels]
    departments = list(DEPARTMENTS)
    department_weights = [DEPARTMENTS[d] for d in departments]

    drawn = []
    for _ in range(num_patients):
        arrival = round(_arrival_time(rng), 2)
        priority = rng.choices(levels, weights=level_weights)[0]
        department = rng.choices(departments, weights=department_weights)[0]
        consult = _consult_minutes(rng, priority)
        emergency = priority == 1 and rng.random() < EMERGENCY_SHARE
        drawn.append((arrival, priority, department, consult, emergency))

    # Sort by arrival. The other fields break exact ties, so the order never
    # depends on anything but the seed.
    drawn.sort()
    return [
        SimPatient(
            id=i,
            token=i,
            name="Patient %d" % i,
            department=department,
            priority=priority,
            arrival_time=arrival,
            est_consult_mins=consult,
            emergency=emergency,
        )
        for i, (arrival, priority, department, consult, emergency) in enumerate(drawn, start=1)
    ]

