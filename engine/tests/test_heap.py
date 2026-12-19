import random

import pytest

from engine.heap import MinHeap


def drain(heap):
    out = []
    while heap:
        out.append(heap.extract_min())
    return out


def test_new_heap_is_empty():
    h = MinHeap()
    assert len(h) == 0
    assert not h


def test_insert_and_peek_track_the_minimum():
    h = MinHeap()
    for value in [5, 3, 8, 1, 9, 2]:
        h.insert(value)
    assert h.peek() == 1
    assert len(h) == 6
    assert h.peek() == 1  # peek does not remove


def test_extract_returns_sorted_order():
    h = MinHeap()
    for value in [7, 3, 9, 1, 4, 4, 0, 12]:
        h.insert(value)
    assert drain(h) == [0, 1, 3, 4, 4, 7, 9, 12]


def test_extract_and_peek_on_empty_raise():
    h = MinHeap()
    with pytest.raises(IndexError):
        h.extract_min()
    with pytest.raises(IndexError):
        h.peek()


def test_single_element():
    h = MinHeap()
    h.insert(42)
    assert h.peek() == 42
    assert h.extract_min() == 42
    assert not h


def test_heapify_builds_a_valid_heap():
    values = [9, 4, 7, 1, 8, 2, 6, 3, 5, 0]
    h = MinHeap(values)
    assert h.is_valid()
    assert h.peek() == 0
    assert drain(h) == sorted(values)


def test_heapify_replaces_old_contents():
    h = MinHeap([5, 6, 7])
    h.heapify([3, 1, 2])
    assert drain(h) == [1, 2, 3]


def test_heapify_empty():
    h = MinHeap([])
    assert len(h) == 0


def test_key_function_orders_by_key():
    h = MinHeap(key=lambda word: len(word))
    for word in ["pharmacy", "lab", "triage", "eye"]:
        h.insert(word)
    assert h.extract_min() == "lab"
    assert h.extract_min() == "eye"


def test_equal_keys_leave_in_insertion_order():
    h = MinHeap(key=lambda pair: pair[0])
    for i, label in enumerate("abcdefghij"):
        h.insert((1, label))
    assert [label for _, label in drain(h)] == list("abcdefghij")


def test_items_that_cannot_be_compared_are_fine_when_keys_tie():
    class Opaque:
        pass

    h = MinHeap(key=lambda x: 0)
    for _ in range(5):
        h.insert(Opaque())
    assert len(drain(h)) == 5


def test_heap_property_holds_after_every_operation():
    rng = random.Random(1)
    h = MinHeap()
    for _ in range(500):
        if h and rng.random() < 0.4:
            h.extract_min()
        else:
            h.insert(rng.randint(0, 100))
        assert h.is_valid()


def test_matches_sorted_on_random_input():
    rng = random.Random(7)
    for size in (0, 1, 2, 3, 10, 257, 1000):
        values = [rng.randint(-50, 50) for _ in range(size)]
        built = MinHeap(values)
        inserted = MinHeap()
        for v in values:
            inserted.insert(v)
        assert drain(built) == sorted(values)
        assert drain(inserted) == sorted(values)


def test_interleaved_operations_match_a_reference_list():
    rng = random.Random(3)
    h = MinHeap()
    reference = []
    for _ in range(2000):
        if reference and rng.random() < 0.45:
            reference.sort()
            assert h.extract_min() == reference.pop(0)
        else:
            value = rng.randint(0, 1000)
            h.insert(value)
            reference.append(value)
        if reference:
            assert h.peek() == min(reference)
    assert len(h) == len(reference)


def test_sorted_items_does_not_change_the_heap():
    h = MinHeap([5, 2, 9, 1, 7])
    assert h.sorted_items() == [1, 2, 5, 7, 9]
    assert len(h) == 5
    assert h.is_valid()
    assert drain(h) == [1, 2, 5, 7, 9]


# ----- removal by ident ----------------------------------------------------


def make_indexed():
    return MinHeap(key=lambda t: t[1], ident=lambda t: t[0])


def test_remove_from_the_middle():
    h = make_indexed()
    for item in [("a", 5), ("b", 1), ("c", 9), ("d", 3), ("e", 7)]:
        h.insert(item)
    assert h.remove("c") == ("c", 9)
    assert h.is_valid()
    assert [name for name, _ in drain(h)] == ["b", "d", "a", "e"]


def test_remove_the_minimum_and_the_last_entry():
    h = make_indexed()
    for item in [("a", 1), ("b", 2), ("c", 3)]:
        h.insert(item)
    assert h.remove("a") == ("a", 1)
    assert h.remove("c") == ("c", 3)
    assert h.is_valid()
    assert h.peek() == ("b", 2)


def test_remove_triggering_sift_up():
    # Removing a node can pull a small leaf from another branch into its place.
    h = make_indexed()
    items = [("r", 1), ("l", 10), ("rr", 2), ("ll", 11), ("lr", 12), ("rl", 3), ("rrr", 4)]
    for item in items:
        h.insert(item)
    h.remove("l")
    assert h.is_valid()


def test_remove_unknown_ident_raises():
    h = make_indexed()
    h.insert(("a", 1))
    with pytest.raises(KeyError):
        h.remove("zzz")


def test_contains_and_get():
    h = make_indexed()
    h.insert(("a", 1))
    assert "a" in h
    assert "b" not in h
    assert h.get("a") == ("a", 1)
    h.extract_min()
    assert "a" not in h


def test_duplicate_ident_rejected():
    h = make_indexed()
    h.insert(("a", 1))
    with pytest.raises(ValueError):
        h.insert(("a", 2))
    assert len(h) == 1
    assert h.is_valid()


def test_duplicate_ident_in_heapify_rejected_and_heap_untouched():
    h = make_indexed()
    h.insert(("a", 1))
    with pytest.raises(ValueError):
        h.heapify([("x", 1), ("x", 2)])
    assert len(h) == 1
    assert h.is_valid()


def test_ident_operations_need_an_ident_function():
    h = MinHeap([1, 2, 3])
    with pytest.raises(TypeError):
        h.remove(1)
    with pytest.raises(TypeError):
        1 in h


def test_random_removals_keep_everything_consistent():
    rng = random.Random(11)
    h = make_indexed()
    live = {}
    next_id = 0
    for _ in range(3000):
        action = rng.random()
        if action < 0.5 or not live:
            item = (next_id, rng.randint(0, 200))
            live[next_id] = item
            h.insert(item)
            next_id += 1
        elif action < 0.75:
            victim = rng.choice(list(live))
            assert h.remove(victim) == live.pop(victim)
        else:
            out = h.extract_min()
            assert out[1] == min(v[1] for v in live.values())
            del live[out[0]]
        assert h.is_valid()
    assert len(h) == len(live)
