import itertools
import random

import pytest

from engine import PRIORITY_WEIGHTS, STRATEGIES, make_scheduler
from shared.models import Patient


def patient(pid, priority=3, arrival=0.0, consult=10.0, department="medicine"):
    return Patient(
        id=pid,
        token=pid,
        name="P%d" % pid,
        department=department,
        priority=priority,
        arrival_time=arrival,
        est_consult_mins=consult,
    )


def call_order(strategy, patients, now=1000.0, **options):
    sched = make_scheduler(strategy, **options)
    for p in patients:
        sched.add(p)
    out = []
    while sched.size():
        out.append(sched.next_patient(now).id)
    return out


# ----- the agreed interface ------------------------------------------------


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_empty_scheduler_returns_none(strategy):
    sched = make_scheduler(strategy)
    assert sched.size() == 0
    assert sched.next_patient(0) is None


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_size_follows_add_and_next(strategy):
    sched = make_scheduler(strategy)
    for i in range(5):
        sched.add(patient(i, arrival=i))
        assert sched.size() == i + 1
    for i in range(5):
        assert sched.next_patient(100) is not None
        assert sched.size() == 4 - i


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_every_patient_is_returned_exactly_once(strategy):
    rng = random.Random(5)
    patients = [
        patient(i, rng.randint(1, 5), rng.uniform(0, 200), rng.uniform(3, 30))
        for i in range(200)
    ]
    assert sorted(call_order(strategy, patients)) == list(range(200))


def test_unknown_strategy_is_rejected_with_the_valid_names():
    with pytest.raises(ValueError) as err:
        make_scheduler("lifo")
    for name in STRATEGIES:
        assert name in str(err.value)


def test_five_strategies_are_available():
    assert set(STRATEGIES) == {"fcfs", "sjf", "priority", "priority_aging", "smith"}


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_duplicate_patient_id_rejected(strategy):
    sched = make_scheduler(strategy)
    sched.add(patient(1))
    with pytest.raises(ValueError):
        sched.add(patient(1))
    assert sched.size() == 1


@pytest.mark.parametrize("strategy", STRATEGIES)
@pytest.mark.parametrize(
    "bad",
    [
        dict(priority=0),
        dict(priority=6),
        dict(consult=0),
        dict(consult=-4),
        dict(consult=float("nan")),
        dict(arrival=float("inf")),
    ],
)
def test_invalid_patients_are_rejected(strategy, bad):
    sched = make_scheduler(strategy)
    with pytest.raises(ValueError):
        sched.add(patient(1, **bad))
    assert sched.size() == 0


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_remove_and_peek(strategy):
    sched = make_scheduler(strategy)
    for i in range(4):
        sched.add(patient(i, priority=i + 1, arrival=i))
    first = sched.peek()
    assert sched.size() == 4  # peek does not remove
    assert sched.remove(first.id).id == first.id
    assert sched.remove(first.id) is None
    assert first.id not in sched
    assert sched.size() == 3
    assert sched.next_patient(10).id != first.id


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_waiting_lists_the_call_order_without_consuming(strategy):
    rng = random.Random(9)
    sched = make_scheduler(strategy)
    for i in range(30):
        sched.add(patient(i, rng.randint(1, 5), rng.uniform(0, 100), rng.uniform(3, 30)))
    preview = [p.id for p in sched.waiting()]
    assert sched.size() == 30
    actual = [sched.next_patient(0).id for _ in range(30)]
    assert preview == actual


# ----- FCFS ----------------------------------------------------------------


def test_fcfs_orders_by_arrival_and_ignores_priority_and_length():
    ps = [
        patient(1, priority=5, arrival=30, consult=5),
        patient(2, priority=1, arrival=20, consult=60),
        patient(3, priority=3, arrival=10, consult=1),
    ]
    assert call_order("fcfs", ps) == [3, 2, 1]


def test_fcfs_ties_go_to_the_lower_id():
    ps = [patient(2, arrival=5), patient(1, arrival=5), patient(3, arrival=5)]
    assert call_order("fcfs", ps) == [1, 2, 3]


# ----- SJF -----------------------------------------------------------------


def test_sjf_orders_by_consult_time():
    ps = [
        patient(1, consult=30, arrival=0),
        patient(2, consult=5, arrival=9),
        patient(3, consult=15, arrival=3),
    ]
    assert call_order("sjf", ps) == [2, 3, 1]


def test_sjf_ties_go_to_the_earlier_arrival():
    ps = [patient(1, consult=10, arrival=7), patient(2, consult=10, arrival=2)]
    assert call_order("sjf", ps) == [2, 1]


def total_wait(order, by_id):
    clock, total = 0.0, 0.0
    for pid in order:
        total += clock
        clock += by_id[pid].est_consult_mins
    return total


def weighted_completion(order, by_id, weights):
    clock, total = 0.0, 0.0
    for pid in order:
        clock += by_id[pid].est_consult_mins
        total += weights[by_id[pid].priority] * clock
    return total


def test_sjf_gives_the_lowest_total_wait_of_all_orders():
    rng = random.Random(21)
    for _ in range(25):
        ps = [patient(i, rng.randint(1, 5), 0, rng.randint(2, 40)) for i in range(6)]
        by_id = {p.id: p for p in ps}
        best = min(total_wait(perm, by_id) for perm in itertools.permutations(by_id))
        assert total_wait(call_order("sjf", ps), by_id) == pytest.approx(best)


# ----- Priority ------------------------------------------------------------


def test_priority_serves_urgent_cases_first():
    ps = [
        patient(1, priority=5, arrival=0),
        patient(2, priority=3, arrival=1),
        patient(3, priority=1, arrival=50),
        patient(4, priority=2, arrival=2),
    ]
    assert call_order("priority", ps) == [3, 4, 2, 1]


def test_priority_ties_go_to_the_earlier_arrival():
    ps = [patient(1, 2, arrival=9), patient(2, 2, arrival=1), patient(3, 2, arrival=5)]
    assert call_order("priority", ps) == [2, 3, 1]


def test_priority_can_starve_a_follow_up():
    # The follow up arrives first but a steady stream of urgent patients
    # is always served ahead of it.
    sched = make_scheduler("priority")
    sched.add(patient(0, priority=5, arrival=0))
    served = []
    for minute in range(1, 200):
        sched.add(patient(minute, priority=2, arrival=minute))
        served.append(sched.next_patient(minute).id)
    assert 0 not in served


# ----- Priority with aging -------------------------------------------------


def test_aging_effective_priority_formula():
    sched = make_scheduler("priority_aging")  # 30 minute default
    p = patient(1, priority=5, arrival=10)
    assert sched.effective_priority(p, now=10) == pytest.approx(5.0)
    assert sched.effective_priority(p, now=40) == pytest.approx(4.0)
    assert sched.effective_priority(p, now=130) == pytest.approx(1.0)


def test_aging_with_nothing_waited_behaves_like_priority():
    ps = [patient(i, priority=p, arrival=0) for i, p in enumerate([4, 1, 5, 2, 3])]
    assert call_order("priority_aging", ps) == call_order("priority", ps)


def test_aging_lets_a_long_waiter_overtake_a_newer_urgent_patient():
    old_follow_up = patient(1, priority=5, arrival=0)
    new_urgent = patient(2, priority=1, arrival=130)  # 130 min later
    # At t=130 the follow up has waited 130 min: effective 5 - 130/30 = 0.67
    # which beats a fresh critical patient at 1.0.
    assert call_order("priority_aging", [old_follow_up, new_urgent], now=130) == [1, 2]


def test_aging_still_serves_a_fresh_urgent_patient_first_when_the_gap_is_small():
    follow_up = patient(1, priority=5, arrival=0)
    urgent = patient(2, priority=1, arrival=60)  # 5-2=3 vs 1
    assert call_order("priority_aging", [follow_up, urgent], now=60) == [2, 1]


def test_aging_matches_sorting_by_effective_priority_at_any_time():
    # The heap uses a fixed key. It must give the same order as sorting by
    # the time dependent effective priority at every moment in time.
    rng = random.Random(4)
    ps = [
        patient(i, rng.randint(1, 5), rng.uniform(0, 300), rng.uniform(3, 30))
        for i in range(80)
    ]
    sched = make_scheduler("priority_aging", aging_minutes=25)
    for p in ps:
        sched.add(p)
    heap_order = [p.id for p in sched.waiting()]
    for now in (300, 500, 2000):
        expected = sorted(
            ps, key=lambda p: (sched.effective_priority(p, now), p.arrival_time, p.id)
        )
        assert heap_order == [p.id for p in expected]


def test_aging_bounds_how_long_a_follow_up_can_wait():
    """With aging a follow up cannot be passed by anyone who arrives more
    than (5 - 1) * 30 = 120 minutes after it, however urgent they are."""
    sched = make_scheduler("priority_aging")
    sched.add(patient(0, priority=5, arrival=0))
    served_at = None
    for minute in range(1, 400):
        sched.add(patient(minute, priority=1, arrival=minute))
        if sched.next_patient(minute).id == 0:
            served_at = minute
            break
    assert served_at is not None
    assert served_at <= 120


def test_aging_minutes_must_be_positive():
    with pytest.raises(ValueError):
        make_scheduler("priority_aging", aging_minutes=0)


def test_shorter_aging_window_lets_waiters_catch_up_sooner():
    ps = [patient(1, priority=5, arrival=0), patient(2, priority=1, arrival=40)]
    assert call_order("priority_aging", ps, aging_minutes=30) == [2, 1]
    assert call_order("priority_aging", ps, aging_minutes=10) == [1, 2]


# ----- Smith's rule --------------------------------------------------------


def test_smith_prefers_a_high_weight_short_consult():
    ps = [
        patient(1, priority=5, consult=5),   # ratio 5 / 1
        patient(2, priority=1, consult=20),  # 20 / 16 = 1.25
        patient(3, priority=3, consult=10),  # 10 / 4 = 2.5
    ]
    assert call_order("smith", ps) == [2, 3, 1]


def test_smith_orders_by_ratio_of_time_to_weight():
    rng = random.Random(8)
    ps = [patient(i, rng.randint(1, 5), 0, rng.uniform(2, 40)) for i in range(50)]
    ids = call_order("smith", ps)
    by_id = {p.id: p for p in ps}
    ratios = [by_id[i].est_consult_mins / PRIORITY_WEIGHTS[by_id[i].priority] for i in ids]
    assert ratios == sorted(ratios)


def test_smith_minimises_weighted_completion_time_of_all_orders():
    rng = random.Random(33)
    for _ in range(25):
        ps = [patient(i, rng.randint(1, 5), 0, rng.randint(2, 40)) for i in range(6)]
        by_id = {p.id: p for p in ps}
        best = min(
            weighted_completion(perm, by_id, PRIORITY_WEIGHTS)
            for perm in itertools.permutations(by_id)
        )
        got = weighted_completion(call_order("smith", ps), by_id, PRIORITY_WEIGHTS)
        assert got == pytest.approx(best)


def test_smith_accepts_custom_weights_and_checks_them():
    flat = {level: 1.0 for level in range(1, 6)}
    ps = [patient(1, 1, consult=30), patient(2, 5, consult=5)]
    assert call_order("smith", ps, weights=flat) == [2, 1]  # behaves like SJF
    with pytest.raises(ValueError):
        make_scheduler("smith", weights={1: 1.0})
    with pytest.raises(ValueError):
        make_scheduler("smith", weights={**flat, 3: 0})


# ----- the strategies really differ ----------------------------------------


def test_strategies_give_different_orders_on_the_same_queue():
    ps = [
        patient(1, priority=5, arrival=0, consult=5),
        patient(2, priority=1, arrival=10, consult=40),
        patient(3, priority=3, arrival=20, consult=10),
    ]
    orders = {s: tuple(call_order(s, ps, now=20)) for s in STRATEGIES}
    assert orders["fcfs"] == (1, 2, 3)
    assert orders["sjf"] == (1, 3, 2)
    assert orders["priority"] == (2, 3, 1)
    assert orders["smith"] == (2, 3, 1)
    assert orders["priority_aging"] == (2, 3, 1)
    assert len(set(orders.values())) >= 3
