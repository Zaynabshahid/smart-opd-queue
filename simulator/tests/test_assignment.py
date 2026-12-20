import inspect
import random
from itertools import product

import pytest

from shared import mocks
from shared.models import Doctor, Patient
from simulator.assignment import (
    MAX_BRUTE_FORCE_PATIENTS,
    METHODS,
    assign_doctor,
    makespan,
    plan_assignment,
)


def P(i, consult):
    return Patient(i, i, "P%d" % i, "medicine", 3, 0.0, float(consult))


def D(i, free_at=0.0):
    return Doctor(i, "D%d" % i, "medicine", i, float(free_at))


def jobs(*consults):
    return [P(i, c) for i, c in enumerate(consults, start=1)]


def best_by_hand(consults, m):
    """Smallest makespan over every assignment, written separately."""
    best = float("inf")
    for choice in product(range(m), repeat=len(consults)):
        loads = [0.0] * m
        for c, k in zip(consults, choice):
            loads[k] += c
        best = min(best, max(loads))
    return best


# ----- assign_doctor ----------------------------------------------------------


def test_greedy_picks_the_doctor_free_soonest_and_moves_them_forward():
    doctors = [D(1, 30), D(2, 5), D(3, 12)]
    chosen = assign_doctor(P(1, 10), doctors, now=0.0)
    assert chosen.id == 2
    assert chosen.free_at == 15
    assert [d.free_at for d in doctors] == [30, 15, 12]


def test_a_doctor_free_in_the_past_starts_now():
    doctors = [D(1, 2)]
    assign_doctor(P(1, 10), doctors, now=20.0)
    assert doctors[0].free_at == 30


def test_ties_go_to_the_smaller_doctor_id():
    doctors = [D(3), D(1), D(2)]
    assert assign_doctor(P(1, 5), doctors, 0.0).id == 1


def test_repeated_calls_build_a_greedy_schedule():
    doctors = [D(1), D(2)]
    picks = [assign_doctor(p, doctors, 0.0).id for p in jobs(4, 4, 1, 1)]
    assert picks == [1, 2, 1, 2]
    assert [d.free_at for d in doctors] == [5, 5]


@pytest.mark.parametrize("method", METHODS)
def test_every_method_agrees_for_one_patient(method):
    doctors = [D(1, 9), D(2, 3)]
    chosen = assign_doctor(P(1, 4), doctors, 0.0, method)
    assert chosen in doctors and chosen.id == 2


def test_assign_doctor_has_the_same_signature_as_the_mock():
    real = inspect.signature(assign_doctor)
    mock = inspect.signature(mocks.assign_doctor)
    assert list(real.parameters) == list(mock.parameters)
    assert real.parameters["method"].default == mock.parameters["method"].default == "greedy"


def test_bad_method_or_no_doctors():
    with pytest.raises(ValueError):
        assign_doctor(P(1, 4), [D(1)], 0.0, "random")
    with pytest.raises(ValueError):
        assign_doctor(P(1, 4), [], 0.0)
    with pytest.raises(ValueError):
        assign_doctor(P(1, 4), [D(1), D(1)], 0.0)


# ----- plan_assignment --------------------------------------------------------


def test_lpt_beats_greedy_on_a_known_case():
    # Greedy in order: 1 to A, 1 to B, then the 2 lands on A, makespan 3.
    # LPT puts the 2 first and gets the optimum of 2.
    patients = jobs(1, 1, 2)
    assert makespan(patients, 2, "greedy") == 3
    assert makespan(patients, 2, "lpt") == 2
    assert makespan(patients, 2, "brute_force") == 2


def test_brute_force_beats_lpt_on_the_classic_case():
    # LPT: 3 and 3, then 2 and 2, then the last 2 makes 7. Best is 3+3 and 2+2+2 = 6.
    patients = jobs(3, 3, 2, 2, 2)
    assert makespan(patients, 2, "greedy") == 7
    assert makespan(patients, 2, "lpt") == 7
    assert makespan(patients, 2, "brute_force") == 6


@pytest.mark.parametrize("method", METHODS)
def test_every_patient_is_assigned_once_and_times_add_up(method):
    rng = random.Random(4)
    patients = jobs(*[rng.randint(1, 20) for _ in range(7)])
    doctors = [D(1, 3), D(2), D(3, 8)]
    plan = plan_assignment(patients, doctors, 1.0, method)
    assert sorted(a["patient_id"] for a in plan["assignments"]) == [p.id for p in patients]
    consult = {p.id: p.est_consult_mins for p in patients}
    start_at = {1: 3.0, 2: 1.0, 3: 8.0}
    for d in (1, 2, 3):
        mine = sorted((a for a in plan["assignments"] if a["doctor_id"] == d), key=lambda a: a["start"])
        t = start_at[d]
        for a in mine:
            assert a["start"] == pytest.approx(t)
            assert a["end"] == pytest.approx(t + consult[a["patient_id"]])
            t = a["end"]
    assert plan["makespan"] == max(a["end"] for a in plan["assignments"])
    assert [d.free_at for d in doctors] == [3, 0, 8]  # doctors are not changed


def test_brute_force_matches_a_separate_check_on_random_cases():
    rng = random.Random(10)
    for _ in range(60):
        m = rng.randint(1, 3)
        consults = [rng.randint(1, 15) for _ in range(rng.randint(1, 6))]
        assert makespan(jobs(*consults), m, "brute_force") == best_by_hand(consults, m)


def test_greedy_and_lpt_never_beat_the_optimum():
    rng = random.Random(11)
    for _ in range(60):
        m = rng.randint(2, 3)
        patients = jobs(*[rng.randint(1, 15) for _ in range(rng.randint(2, 7))])
        best = makespan(patients, m, "brute_force")
        assert makespan(patients, m, "greedy") >= best
        assert makespan(patients, m, "lpt") >= best


def test_lpt_sorts_longest_first():
    plan = plan_assignment(jobs(2, 9, 5), [D(1)], 0.0, "lpt")
    assert [a["patient_id"] for a in plan["assignments"]] == [2, 3, 1]


def test_empty_batch_has_makespan_of_the_busiest_doctor():
    assert plan_assignment([], [D(1, 4), D(2, 7)], 0.0)["makespan"] == 7


def test_brute_force_refuses_big_inputs():
    with pytest.raises(ValueError):
        makespan(jobs(*[1] * (MAX_BRUTE_FORCE_PATIENTS + 1)), 2, "brute_force")
    with pytest.raises(ValueError):
        makespan(jobs(*[1] * 10), 5, "brute_force")  # 5^10 cases
