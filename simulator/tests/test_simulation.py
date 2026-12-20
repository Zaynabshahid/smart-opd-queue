import pytest

from engine import STRATEGIES
from engine.schedulers import Scheduler
from shared import mocks
from shared.models import Patient
from simulator import run_simulation, simulation
from simulator.arrivals import OPD_CLOSE, SimPatient, generate_day
from simulator.simulation import compute_metrics, simulate_day


def P(i, arrival, consult, priority=3, emergency=False):
    return SimPatient(i, i, "P%d" % i, "medicine", priority, float(arrival), float(consult), emergency)


def by_id(result):
    return {v.patient.id: v for v in result.visits}


# ----- small days worked out by hand ------------------------------------------


def test_three_patients_one_doctor_by_hand():
    # Patient 1 arrives at 0 for 10 min, 2 at 2 for 5 min, 3 at 4 for 8 min.
    # One doctor, first come first served: 0-10, 10-15, 15-23.
    result = simulate_day("fcfs", 1, [P(1, 0, 10), P(2, 2, 5), P(3, 4, 8)])
    visits = by_id(result)
    assert [(visits[i].start, visits[i].end) for i in (1, 2, 3)] == [(0, 10), (10, 15), (15, 23)]
    assert [visits[i].wait for i in (1, 2, 3)] == [0, 8, 11]
    assert result.unseen == []
    assert result.busy_minutes == {1: 23}


def test_sjf_takes_the_shorter_consult_when_the_doctor_frees_up():
    # At minute 10 patients 2 (8 min) and 3 (5 min) are waiting.
    result = simulate_day("sjf", 1, [P(1, 0, 10), P(2, 2, 8), P(3, 4, 5)])
    visits = by_id(result)
    assert visits[3].start == 10 and visits[2].start == 15


def test_two_doctors_take_patients_in_parallel():
    result = simulate_day("fcfs", 2, [P(1, 0, 10), P(2, 0, 10), P(3, 1, 4)])
    visits = by_id(result)
    assert {visits[1].doctor_id, visits[2].doctor_id} == {1, 2}
    assert visits[3].start == 10


def test_patient_arriving_as_a_doctor_finishes_is_seen_at_once():
    # The consult end at minute 10 is handled before the arrival at minute 10.
    result = simulate_day("fcfs", 1, [P(1, 0, 10), P(2, 10, 5)])
    assert by_id(result)[2].start == 10


def test_critical_arrival_jumps_a_long_queue_under_priority():
    routine = [P(i, 0, 10, priority=5) for i in range(1, 6)]
    critical = P(6, 1, 10, priority=1, emergency=True)
    result = simulate_day("priority", 1, routine + [critical])
    order = [v.patient.id for v in result.visits]
    assert order[:2] == [1, 6]  # patient 1 was already inside, then the critical case
    fcfs_order = [v.patient.id for v in simulate_day("fcfs", 1, routine + [critical]).visits]
    assert fcfs_order[-1] == 6


def test_nobody_starts_at_or_after_closing():
    # One doctor, 30 minute consults, closing at 60: two are seen, one is not.
    result = simulate_day("fcfs", 1, [P(1, 0, 30), P(2, 0, 30), P(3, 0, 30)], close=60)
    assert [v.patient.id for v in result.visits] == [1, 2]
    assert [p.id for p in result.unseen] == [3]


def test_consult_running_past_closing_finishes_but_busy_time_stops_at_closing():
    result = simulate_day("fcfs", 1, [P(1, 50, 30)], close=60)
    assert by_id(result)[1].end == 80
    assert result.busy_minutes[1] == 10


def test_log_records_every_step_in_time_order():
    result = simulate_day("fcfs", 1, [P(1, 0, 10), P(2, 3, 5, priority=1, emergency=True)])
    names = [entry[1] for entry in result.log]
    assert names == ["arrival", "consult_start", "emergency", "consult_end", "consult_start", "consult_end"]
    times = [entry[0] for entry in result.log]
    assert times == sorted(times)


# ----- properties of a full day -----------------------------------------------


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_full_day_invariants(strategy):
    day = generate_day(300, 21)
    result = simulate_day(strategy, 3, day)
    seen = [v.patient.id for v in result.visits]
    unseen = [p.id for p in result.unseen]
    # Everyone is served or unseen, never both and never lost.
    assert sorted(seen + unseen) == [p.id for p in day]
    for v in result.visits:
        assert v.start >= v.patient.arrival_time
        assert v.start < OPD_CLOSE
        assert v.end == pytest.approx(v.start + v.patient.est_consult_mins)
    # A doctor never sees two patients at once.
    for doctor in range(1, 4):
        mine = sorted((v.start, v.end) for v in result.visits if v.doctor_id == doctor)
        assert all(a[1] <= b[0] + 1e-9 for a, b in zip(mine, mine[1:]))
    assert all(0 <= m <= OPD_CLOSE for m in result.busy_minutes.values())


def test_the_same_day_gives_the_same_result():
    day = generate_day(200, 5)
    a = simulate_day("priority_aging", 2, day)
    b = simulate_day("priority_aging", 2, generate_day(200, 5))
    assert [(v.patient.id, v.doctor_id, v.start) for v in a.visits] == [
        (v.patient.id, v.doctor_id, v.start) for v in b.visits
    ]


def test_the_waiting_queue_is_the_real_engine(monkeypatch):
    made = []
    real = simulation.make_scheduler

    def spy(name):
        scheduler = real(name)
        made.append(scheduler)
        return scheduler

    monkeypatch.setattr(simulation, "make_scheduler", spy)
    simulate_day("smith", 2, generate_day(30, 1))
    assert len(made) == 1
    assert isinstance(made[0], Scheduler)
    assert type(made[0]).__module__ == "engine.schedulers"


def test_plain_patients_work_too():
    plain = [Patient(1, 1, "A", "eye", 2, 0.0, 5.0)]
    assert len(simulate_day("fcfs", 1, plain).visits) == 1


def test_no_patients_is_an_empty_day():
    result = simulate_day("fcfs", 2, [])
    assert result.visits == [] and result.unseen == []


def test_bad_input_raises_value_error():
    with pytest.raises(ValueError):
        simulate_day("lifo", 1, [])
    with pytest.raises(ValueError):
        simulate_day("fcfs", 0, [])
    with pytest.raises(ValueError):
        simulate_day("fcfs", 1, [P(1, 0, 10, priority=9)])


# ----- run_simulation and the metrics -----------------------------------------

@pytest.mark.parametrize("strategy", STRATEGIES)
def test_run_simulation_has_exactly_the_mock_keys(strategy):
    real = run_simulation(strategy, 3, 120, 42)
    assert set(real) == set(mocks.run_simulation(strategy, 3, 120, 42))
    assert real["strategy"] == strategy


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_metrics_are_sensible(strategy):
    m = run_simulation(strategy, 3, 200, 42)
    assert m["patients_served"] + m["left_unseen"] == 200
    assert 0 <= m["avg_wait"] <= m["max_wait"]
    assert 0 <= m["critical_wait"] <= m["max_wait"]
    assert 0 < m["doctor_utilization"] <= 1
    assert isinstance(m["left_unseen"], int) and isinstance(m["patients_served"], int)


def test_same_arguments_give_the_same_metrics():
    assert run_simulation("smith", 4, 250, 9) == run_simulation("smith", 4, 250, 9)


def test_a_different_seed_changes_the_metrics():
    assert run_simulation("fcfs", 3, 200, 1) != run_simulation("fcfs", 3, 200, 2)


def test_strategies_behave_as_the_theory_says_on_a_busy_day():
    results = {s: run_simulation(s, 3, 200, 42) for s in STRATEGIES}
    assert results["priority"]["critical_wait"] < results["fcfs"]["critical_wait"]
    assert results["smith"]["critical_wait"] < results["fcfs"]["critical_wait"]
    assert results["sjf"]["avg_wait"] < results["fcfs"]["avg_wait"]
    # aging trades some of the critical wait for a shorter worst case
    assert results["priority_aging"]["max_wait"] < results["priority"]["max_wait"]


def test_more_doctors_means_shorter_waits():
    few = run_simulation("fcfs", 2, 200, 3)
    many = run_simulation("fcfs", 8, 200, 3)
    assert many["avg_wait"] < few["avg_wait"]
    assert many["left_unseen"] <= few["left_unseen"]


def test_a_quiet_day_has_nobody_left_unseen():
    m = run_simulation("fcfs", 10, 20, 4)
    assert m["left_unseen"] == 0 and m["patients_served"] == 20


def test_a_day_without_critical_patients_gives_zero_critical_wait():
    result = simulate_day("fcfs", 1, [P(1, 0, 10, priority=4)])
    assert compute_metrics(result)["critical_wait"] == 0.0


def test_hand_worked_metrics():
    result = simulate_day("fcfs", 1, [P(1, 0, 10, priority=1), P(2, 2, 5), P(3, 4, 8)], close=60)
    assert compute_metrics(result) == {
        "strategy": "fcfs",
        "avg_wait": round((0 + 8 + 11) / 3, 2),
        "max_wait": 11.0,
        "critical_wait": 0.0,
        "left_unseen": 0,
        "doctor_utilization": round(23 / 60, 3),
        "patients_served": 3,
    }


@pytest.mark.parametrize(
    "args",
    [
        ("lifo", 3, 100, 1),
        ("fcfs", 0, 100, 1),
        ("fcfs", -2, 100, 1),
        ("fcfs", 3, 0, 1),
        ("fcfs", 3, 100, "seed"),
        ("fcfs", 2.5, 100, 1),
        (None, 3, 100, 1),
    ],
)
def test_bad_input_to_run_simulation_raises_value_error(args):
    with pytest.raises(ValueError):
        run_simulation(*args)


def test_largest_input_the_backend_allows_is_fast():
    import time

    start = time.perf_counter()
    for strategy in STRATEGIES:
        run_simulation(strategy, 50, 5000, 42)
    assert time.perf_counter() - start < 10
