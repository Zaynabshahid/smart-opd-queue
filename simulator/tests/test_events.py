import random

import pytest

from shared.models import Patient
from simulator.events import ARRIVAL, CONSULT_END, EMERGENCY, Event, EventQueue


def patient(i):
    return Patient(i, i, "P%d" % i, "medicine", 3, 0.0, 10.0)


def test_events_come_out_in_time_order():
    rng = random.Random(3)
    queue = EventQueue()
    times = [round(rng.uniform(0, 300), 1) for _ in range(200)]
    for i, t in enumerate(times):
        queue.push(Event(t, ARRIVAL, patient=patient(i)))
    out = [queue.pop().time for _ in range(len(times))]
    assert out == sorted(times)
    assert not queue


def test_same_minute_order_is_consult_end_then_emergency_then_arrival():
    queue = EventQueue()
    queue.push(Event(10.0, ARRIVAL, patient=patient(1)))
    queue.push(Event(10.0, EMERGENCY, patient=patient(2)))
    queue.push(Event(10.0, CONSULT_END, patient=patient(3)))
    assert [queue.pop().name for _ in range(3)] == ["consult_end", "emergency", "arrival"]


def test_equal_events_keep_insertion_order():
    queue = EventQueue()
    for i in range(5):
        queue.push(Event(4.0, ARRIVAL, patient=patient(i)))
    assert [queue.pop().patient.id for _ in range(5)] == [0, 1, 2, 3, 4]


def test_peek_does_not_remove_and_len_counts():
    queue = EventQueue()
    queue.push(Event(5.0, ARRIVAL))
    queue.push(Event(1.0, ARRIVAL))
    assert queue.peek().time == 1.0
    assert len(queue) == 2


def test_empty_queue_and_unknown_kind():
    queue = EventQueue()
    with pytest.raises(IndexError):
        queue.pop()
    with pytest.raises(ValueError):
        queue.push(Event(0.0, 99))
