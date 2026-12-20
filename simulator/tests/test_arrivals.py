from collections import Counter

import pytest

from engine import make_scheduler
from shared.models import PRIORITY_LEVELS, Patient
from simulator.arrivals import (
    CONSULT_MAX,
    CONSULT_MEAN,
    CONSULT_MIN,
    DEPARTMENTS,
    LAST_TOKEN,
    OPD_OPEN,
    PRIORITY_MIX,
    generate_day,
)


def test_tables_cover_every_level():
    assert set(PRIORITY_MIX) == set(CONSULT_MEAN) == set(PRIORITY_LEVELS)
    assert abs(sum(PRIORITY_MIX.values()) - 1) < 1e-9


def test_same_seed_gives_the_same_day():
    assert generate_day(300, 7) == generate_day(300, 7)


def test_different_seed_gives_a_different_day():
    assert generate_day(300, 7) != generate_day(300, 8)


def test_exact_count_sorted_and_inside_opening_hours():
    day = generate_day(500, 1)
    assert len(day) == 500
    times = [p.arrival_time for p in day]
    assert times == sorted(times)
    assert all(OPD_OPEN <= t <= LAST_TOKEN for t in times)


def test_ids_and_tokens_follow_arrival_order():
    day = generate_day(50, 3)
    assert [p.id for p in day] == list(range(1, 51))
    assert [p.token for p in day] == list(range(1, 51))


def test_patients_are_shared_patient_objects():
    assert all(isinstance(p, Patient) for p in generate_day(20, 1))


def test_morning_rush_is_the_busiest_hour():
    day = generate_day(2000, 5)
    per_hour = Counter(int(p.arrival_time // 60) for p in day)
    # 8:30 to 10:30 is the rush, so 9:00 to 10:00 beats every other hour.
    assert per_hour[1] == max(per_hour.values())
    assert per_hour[1] > 2 * per_hour[3]


def test_priority_mix_is_close_to_the_table():
    day = generate_day(5000, 11)
    counts = Counter(p.priority for p in day)
    assert set(counts) == set(PRIORITY_LEVELS)
    for level, share in PRIORITY_MIX.items():
        assert abs(counts[level] / len(day) - share) < 0.02


def test_departments_are_the_backend_ones():
    assert {p.department for p in generate_day(500, 2)} == set(DEPARTMENTS)


def test_consult_times_are_positive_capped_and_longer_for_urgent_cases():
    day = generate_day(3000, 4)
    assert all(CONSULT_MIN <= p.est_consult_mins <= CONSULT_MAX for p in day)

    def mean(level):
        values = [p.est_consult_mins for p in day if p.priority == level]
        return sum(values) / len(values)

    assert mean(1) > mean(3) > mean(5)


def test_only_critical_patients_are_emergencies_and_some_are():
    day = generate_day(2000, 9)
    emergencies = [p for p in day if p.emergency]
    assert emergencies
    assert all(p.priority == 1 for p in emergencies)
    assert len(emergencies) < sum(p.priority == 1 for p in day)


def test_every_patient_is_accepted_by_the_real_engine():
    scheduler = make_scheduler("fcfs")
    for p in generate_day(400, 6):
        scheduler.add(p)  # raises ValueError on a bad priority or consult time
    assert scheduler.size() == 400


def test_a_single_patient_day_works():
    assert len(generate_day(1, 0)) == 1


@pytest.mark.parametrize("bad", [0, -3, 2.5, "10", None, True])
def test_bad_patient_counts_are_rejected(bad):
    with pytest.raises(ValueError):
        generate_day(bad, 1)


@pytest.mark.parametrize("bad", [1.5, "42", None, False])
def test_bad_seeds_are_rejected(bad):
    with pytest.raises(ValueError):
        generate_day(10, bad)
