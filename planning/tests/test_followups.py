import itertools
import random

import pytest

from planning import (
    activity_selection,
    compare_methods,
    knapsack,
    plan_followups,
    weighted_interval_scheduling,
    weighted_interval_table,
)
from planning.examples import FOLLOWUP_REQUESTS, FREE_SLOTS


def compatible(chosen):
    ordered = sorted(chosen)
    return all(a[1] <= b[0] for a, b in zip(ordered, ordered[1:]))


def brute_force(intervals):
    """Best count and best weight over every subset of intervals."""
    best_count = best_weight = 0
    for size in range(len(intervals) + 1):
        for subset in itertools.combinations(intervals, size):
            if compatible(subset):
                best_count = max(best_count, size)
                best_weight = max(best_weight, sum(iv[2] for iv in subset))
    return best_count, best_weight


def random_intervals(rng, n):
    out = []
    for key in range(n):
        start = rng.randint(0, 40)
        out.append((start, start + rng.randint(1, 15), rng.randint(1, 9), key))
    return out


# ----- the algorithms on their own --------------------------------------------


def test_activity_selection_picks_earliest_finishing():
    intervals = [(0, 6, 1, "long"), (1, 2, 1, "a"), (3, 4, 1, "b"), (5, 7, 1, "c")]
    assert activity_selection(intervals) == ["a", "b", "c"]


def test_touching_intervals_are_compatible():
    assert activity_selection([(0, 10, 1, "x"), (10, 20, 1, "y")]) == ["x", "y"]


def test_greedy_and_dp_differ_when_weights_differ():
    # one heavy long appointment against three light short ones
    intervals = [(0, 30, 10, "heavy"), (0, 10, 1, "a"), (10, 20, 1, "b"), (20, 30, 1, "c")]
    assert activity_selection(intervals) == ["a", "b", "c"]
    assert weighted_interval_scheduling(intervals) == ["heavy"]


def test_dp_table_follows_the_recurrence():
    intervals = [(0, 3, 2, "a"), (2, 5, 4, "b"), (4, 7, 4, "c"), (6, 9, 7, "d")]
    table = weighted_interval_table(intervals)
    assert table["p"] == [0, 0, 0, 1, 2]
    assert [w for w, _ in table["opt"]] == [0, 2, 4, 6, 11]
    assert table["chosen"] == ["b", "d"]


def test_dp_breaks_weight_ties_towards_more_bookings():
    intervals = [(0, 20, 2, "one"), (0, 10, 1, "a"), (10, 20, 1, "b")]
    assert weighted_interval_scheduling(intervals) == ["a", "b"]


def test_empty_input():
    assert activity_selection([]) == [] and weighted_interval_scheduling([]) == []


@pytest.mark.parametrize("seed", range(60))
def test_both_are_optimal_against_brute_force(seed):
    rng = random.Random(seed)
    intervals = random_intervals(rng, rng.randint(1, 9))
    best_count, best_weight = brute_force(intervals)
    by_key = {iv[3]: iv for iv in intervals}

    greedy = [by_key[k] for k in activity_selection(intervals)]
    assert compatible(greedy) and len(greedy) == best_count

    dp = [by_key[k] for k in weighted_interval_scheduling(intervals)]
    assert compatible(dp) and sum(iv[2] for iv in dp) == best_weight


def test_knapsack_takes_the_heaviest_set_that_fits():
    items = [(10, 5, "a"), (20, 6, "b"), (15, 7, "c"), (25, 9, "d")]
    chosen = knapsack(items, 40)
    assert sum(i[0] for i in items if i[2] in chosen) <= 40
    assert sum(i[1] for i in items if i[2] in chosen) == 16  # d + c


# ----- plan_followups, the agreed interface ------------------------------------


def test_example_day_greedy_books_more_dp_books_heavier():
    result = compare_methods(FOLLOWUP_REQUESTS, FREE_SLOTS)
    assert result["greedy"]["count"] == 7 and result["greedy"]["total_weight"] == 11
    assert result["dp"]["count"] == 4 and result["dp"]["total_weight"] == 14
    assert [b["request_id"] for b in result["dp"]["bookings"]] == ["A", "H", "F", "I"]
    # K asks for 11:40, when the doctor is not free, so neither can book it
    assert "K" in result["greedy"]["rejected"] and "K" in result["dp"]["rejected"]


def test_bookings_never_overlap_and_stay_inside_free_slots():
    for method in ("greedy", "dp"):
        bookings = plan_followups(FOLLOWUP_REQUESTS, FREE_SLOTS, method)
        times = [(b["start"], b["end"]) for b in bookings]
        assert compatible(times)
        for b in bookings:
            slot = FREE_SLOTS[b["slot"]]
            assert slot[0] <= b["start"] < b["end"] <= slot[1]


def test_booking_fields_and_names_are_copied():
    bookings = plan_followups(
        [{"id": 7, "name": "Ali", "token": 12, "start": 600, "duration": 15, "weight": 2}],
        [[600, 700]],
    )
    assert bookings == [
        {"request_id": 7, "start": 600, "end": 615, "weight": 2, "slot": 0, "name": "Ali", "token": 12}
    ]


def test_flexible_requests_fill_the_gaps():
    # the format the backend tests and the mocks use: duration only
    requests = [{"id": "r1", "duration": 15}, {"id": "r2", "duration": 20}, {"id": "r3", "duration": 30}]
    slots = [[540, 580], [600, 630]]
    for method in ("greedy", "dp"):
        bookings = plan_followups(requests, slots, method)
        assert {b["request_id"] for b in bookings} == {"r1", "r2", "r3"}
        assert compatible([(b["start"], b["end"]) for b in bookings])


def test_flexible_greedy_fits_most_dp_fits_heaviest():
    requests = [
        {"id": "big", "duration": 30, "weight": 9},
        {"id": "s1", "duration": 10, "weight": 1},
        {"id": "s2", "duration": 10, "weight": 1},
        {"id": "s3", "duration": 10, "weight": 1},
    ]
    greedy = {b["request_id"] for b in plan_followups(requests, [[0, 30]], "greedy")}
    dp = {b["request_id"] for b in plan_followups(requests, [[0, 30]], "dp")}
    assert greedy == {"s1", "s2", "s3"}
    assert dp == {"big"}


def test_overlapping_free_slots_are_merged():
    bookings = plan_followups([{"id": "x", "start": 10, "end": 40}], [[0, 30], [20, 50]])
    assert len(bookings) == 1 and bookings[0]["slot"] == 0


def test_nothing_fits():
    assert plan_followups([{"id": "x", "duration": 90}], [[0, 30]]) == []
    assert plan_followups([], [[0, 30]], "dp") == []
    assert plan_followups([{"id": "x", "duration": 10}], [], "dp") == []


@pytest.mark.parametrize(
    "requests, slots, method",
    [
        ([{"id": "a", "duration": 5}], [[0, 10]], "random"),
        ([{"id": "a"}], [[0, 10]], "greedy"),
        ([{"id": "a", "start": 5}], [[0, 10]], "greedy"),
        ([{"id": "a", "start": 5, "end": 3}], [[0, 10]], "greedy"),
        ([{"id": "a", "duration": -5}], [[0, 10]], "greedy"),
        ([{"id": "a", "duration": 5, "weight": -1}], [[0, 10]], "dp"),
        ([{"id": "a", "duration": 5}, {"id": "a", "duration": 5}], [[0, 10]], "greedy"),
        ([{"id": "a", "duration": "long"}], [[0, 10]], "greedy"),
        ([{"id": "a", "duration": 5}], [[10, 0]], "greedy"),
        ([{"id": "a", "duration": 5}], [[0]], "greedy"),
        (["not a dict"], [[0, 10]], "greedy"),
    ],
)
def test_bad_input_raises_value_error(requests, slots, method):
    with pytest.raises(ValueError):
        plan_followups(requests, slots, method)
