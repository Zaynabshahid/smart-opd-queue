"""Plan follow up appointments into a doctor's free slots.

Follow up patients usually only need to show a report. Instead of waiting
all day they ask for a time, and the planner decides which requests fit.

A request is a dict:

    {"id": "r1", "start": 600, "end": 615, "weight": 3}   fixed time
    {"id": "r1", "start": 600, "duration": 15}           same thing
    {"id": "r2", "duration": 20, "weight": 1}             any time is fine

Times are minutes (for example minutes since midnight, 600 = 10:00). weight
says how important the follow up is and defaults to 1. A request may also
carry "name" and "token", which are copied into its booking.

free_slots are the doctor's free periods, [[start, end], ...].

Two methods:

greedy  activity selection. Sort the fixed requests by finishing time and
        take each one that does not clash with the last one taken. This
        books the MOST follow ups, but ignores weights.

dp      weighted interval scheduling. Sort by finishing time, and for each
        request j let p(j) be the last request that ends before j starts.
        OPT(j) = max(OPT(j - 1), weight(j) + OPT(p(j))). This books the set
        with the HIGHEST total weight. Ties are broken towards more bookings.

Flexible requests (no start time) are fitted afterwards into whatever time
is left. Greedy places the shortest first, which fits the most of them into
one gap. DP solves a 0/1 knapsack on each gap in turn, which takes the
heaviest set that fits in that gap.
"""

import math
from typing import Dict, List, Optional, Sequence, Tuple

METHODS = ("greedy", "dp")

# ----- the two textbook algorithms -------------------------------------------
#
# Both take intervals as (start, end, weight, key) tuples and return the keys
# chosen. key is any value that identifies the interval.


def _by_finish(intervals: Sequence[tuple]) -> List[tuple]:
    # Ties on finish time are broken by start, then by input order, so the
    # answer never depends on the order Python happens to sort equal keys.
    order = sorted(range(len(intervals)), key=lambda i: (intervals[i][1], intervals[i][0], i))
    return [intervals[i] for i in order]


def activity_selection(intervals: Sequence[tuple]) -> List:
    """Greedy: the largest set of non overlapping intervals. O(n log n).

    Why it is optimal: the interval that finishes first, f, can always be in
    an optimal answer. Take any optimal set, and swap its first interval for
    f. f ends no later, so it clashes with nothing the first one did not
    clash with. Repeat on what is left after f."""
    chosen = []
    last_end = -math.inf
    for start, end, _weight, key in _by_finish(intervals):
        if start >= last_end:  # touching is fine: one ends at 10:15, next starts at 10:15
            chosen.append(key)
            last_end = end
    return chosen


def _last_compatible(ends: List[float], start: float, hi: int) -> int:
    """Binary search: number of intervals among the first hi (sorted by end)
    that end at or before start. Equal to p(j) in 1 based numbering."""
    lo = 0
    while lo < hi:
        mid = (lo + hi) // 2
        if ends[mid] <= start:
            lo = mid + 1
        else:
            hi = mid
    return lo


def weighted_interval_table(intervals: Sequence[tuple]) -> dict:
    """The full DP, kept for display. Intervals sorted by finish time are
    numbered 1..n, and

        p[j]   = largest i < j whose interval ends before interval j starts
        opt[j] = max(opt[j - 1], weight_j + opt[p[j]])      opt[0] = 0

    Each entry of opt is (total weight, number taken), compared as a pair,
    so among equally heavy answers the one with more bookings wins."""
    ordered = _by_finish(intervals)
    n = len(ordered)
    ends = [iv[1] for iv in ordered]
    p = [0] * (n + 1)
    opt: List[Tuple[float, int]] = [(0, 0)] * (n + 1)
    take = [False] * (n + 1)
    for j in range(1, n + 1):
        start, _end, weight, _key = ordered[j - 1]
        p[j] = _last_compatible(ends, start, j - 1)
        with_j = (opt[p[j]][0] + weight, opt[p[j]][1] + 1)
        without_j = opt[j - 1]
        take[j] = with_j > without_j
        opt[j] = with_j if take[j] else without_j

    chosen = []
    j = n
    while j > 0:  # walk back through the table
        if take[j]:
            chosen.append(ordered[j - 1][3])
            j = p[j]
        else:
            j -= 1
    chosen.reverse()
    return {"ordered": ordered, "p": p, "opt": opt, "take": take, "chosen": chosen}


def weighted_interval_scheduling(intervals: Sequence[tuple]) -> List:
    """DP: the set of non overlapping intervals with the largest total
    weight. O(n log n): a sort plus a binary search per interval."""
    return weighted_interval_table(intervals)["chosen"]


def knapsack(items: Sequence[tuple], capacity: int) -> List:
    """0/1 knapsack. items are (size, weight, key) with whole number sizes.
    Returns the keys of the heaviest set whose sizes add up to at most
    capacity; ties go to more items. O(n * capacity)."""
    n = len(items)
    best = [[(0, 0)] * (capacity + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        size, weight, _key = items[i - 1]
        for c in range(capacity + 1):
            best[i][c] = best[i - 1][c]
            if size <= c:
                candidate = (best[i - 1][c - size][0] + weight, best[i - 1][c - size][1] + 1)
                if candidate > best[i][c]:
                    best[i][c] = candidate
    chosen, c = [], capacity
    for i in range(n, 0, -1):
        if best[i][c] != best[i - 1][c]:
            chosen.append(items[i - 1][2])
            c -= items[i - 1][0]
    chosen.reverse()
    return chosen


# ----- input handling ---------------------------------------------------------


def _number(value, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a number, got %r" % (what, value))
    return float(value)


def _clean_slots(free_slots: Sequence) -> List[Tuple[float, float]]:
    slots = []
    for slot in free_slots:
        if isinstance(slot, dict):
            slot = (slot.get("start"), slot.get("end"))
        if not isinstance(slot, (list, tuple)) or len(slot) != 2:
            raise ValueError("a free slot must be [start, end], got %r" % (slot,))
        start, end = _number(slot[0], "slot start"), _number(slot[1], "slot end")
        if end <= start:
            raise ValueError("free slot [%g, %g] ends before it starts" % (start, end))
        slots.append((start, end))
    slots.sort()
    merged: List[Tuple[float, float]] = []
    for start, end in slots:  # overlapping or touching slots become one
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _clean_requests(requests: Sequence) -> List[dict]:
    cleaned, seen = [], set()
    for index, req in enumerate(requests):
        if not isinstance(req, dict):
            raise ValueError("a follow up request must be an object, got %r" % (req,))
        rid = req.get("id", index)
        if rid in seen:
            raise ValueError("request id %r appears twice" % (rid,))
        seen.add(rid)
        weight = _number(req.get("weight", 1), "weight of %r" % (rid,))
        if weight < 0:
            raise ValueError("weight of %r must not be negative" % (rid,))
        start = req.get("start")
        end = req.get("end")
        duration = req.get("duration")
        if start is not None:
            start = _number(start, "start of %r" % (rid,))
            if end is not None:
                end = _number(end, "end of %r" % (rid,))
            elif duration is not None:
                end = start + _number(duration, "duration of %r" % (rid,))
            else:
                raise ValueError("request %r has a start but no end or duration" % (rid,))
            if end <= start:
                raise ValueError("request %r ends before it starts" % (rid,))
            duration = end - start
        else:
            if duration is None:
                raise ValueError("request %r needs a start time or a duration" % (rid,))
            duration = _number(duration, "duration of %r" % (rid,))
            if duration <= 0:
                raise ValueError("duration of %r must be positive" % (rid,))
        cleaned.append(
            {"id": rid, "start": start, "end": end, "duration": duration, "weight": weight,
             "extra": {k: req[k] for k in ("name", "token") if k in req}}
        )
    return cleaned


def _slot_of(start: float, end: float, slots: List[Tuple[float, float]]) -> Optional[int]:
    for i, (a, b) in enumerate(slots):
        if a <= start and end <= b:
            return i
    return None


def _free_gaps(slots, taken: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """What is left of the slots after the taken intervals are removed."""
    gaps = []
    taken = sorted(taken)
    for a, b in slots:
        cursor = a
        for s, e in taken:
            if e <= a or s >= b:
                continue
            if s > cursor:
                gaps.append((cursor, s))
            cursor = max(cursor, e)
        if cursor < b:
            gaps.append((cursor, b))
    return gaps


def _fit_flexible(flexible: List[dict], gaps, method: str) -> Dict:
    """Place requests with no fixed time into the gaps. Returns id -> (start, end)."""
    placed = {}
    if method == "greedy":
        order = sorted(range(len(flexible)), key=lambda i: (flexible[i]["duration"], i))
        cursors = [list(g) for g in gaps]
        for i in order:
            req = flexible[i]
            for gap in cursors:  # first gap with room, earliest first
                if gap[0] + req["duration"] <= gap[1]:
                    placed[req["id"]] = (gap[0], gap[0] + req["duration"])
                    gap[0] += req["duration"]
                    break
        return placed
    remaining = list(range(len(flexible)))
    for start, end in gaps:
        # Whole minutes for the table: round sizes up and the gap down, so a
        # set the table accepts always really fits.
        items = [(math.ceil(flexible[i]["duration"]), flexible[i]["weight"], i) for i in remaining]
        chosen = knapsack(items, int(math.floor(end - start)))
        cursor = start
        for i in chosen:
            req = flexible[i]
            placed[req["id"]] = (cursor, cursor + req["duration"])
            cursor += req["duration"]
        remaining = [i for i in remaining if i not in set(chosen)]
    return placed


# ----- the agreed interface ---------------------------------------------------


def plan_followups(requests: List, free_slots: List, method: str = "greedy") -> List[dict]:
    """Choose which follow up requests to book and when.

    Returns a list of bookings sorted by start time:
        {"request_id", "start", "end", "weight", "slot", plus name and token if given}
    slot is the index of the free slot (after sorting and merging) it sits in.
    Requests that are not in the list could not be booked."""
    if method not in METHODS:
        raise ValueError("method must be greedy or dp, got %r" % (method,))
    slots = _clean_slots(free_slots)
    cleaned = _clean_requests(requests)
    by_id = {req["id"]: req for req in cleaned}

    # A fixed request can only be booked if it lies inside a free slot.
    fixed = [
        (req["start"], req["end"], req["weight"], req["id"])
        for req in cleaned
        if req["start"] is not None and _slot_of(req["start"], req["end"], slots) is not None
    ]
    pick = activity_selection if method == "greedy" else weighted_interval_scheduling
    times = {rid: (by_id[rid]["start"], by_id[rid]["end"]) for rid in pick(fixed)}

    flexible = [req for req in cleaned if req["start"] is None]
    if flexible:
        times.update(_fit_flexible(flexible, _free_gaps(slots, list(times.values())), method))

    bookings = []
    for rid, (start, end) in times.items():
        req = by_id[rid]
        booking = {
            "request_id": rid,
            "start": _plain(start),
            "end": _plain(end),
            "weight": _plain(req["weight"]),
            "slot": _slot_of(start, end, slots),
        }
        booking.update(req["extra"])
        bookings.append(booking)
    bookings.sort(key=lambda b: (b["start"], b["end"]))
    return bookings


def compare_methods(requests: List, free_slots: List) -> dict:
    """Run greedy and DP on the same input and sum up both answers."""
    summary = {}
    all_ids = [req.get("id", i) for i, req in enumerate(requests)]
    for method in METHODS:
        bookings = plan_followups(requests, free_slots, method)
        booked = {b["request_id"] for b in bookings}
        summary[method] = {
            "bookings": bookings,
            "count": len(bookings),
            "total_weight": _plain(sum(b["weight"] for b in bookings)),
            "rejected": [rid for rid in all_ids if rid not in booked],
        }
    return summary


def _plain(value: float):
    return int(value) if float(value).is_integer() else value
