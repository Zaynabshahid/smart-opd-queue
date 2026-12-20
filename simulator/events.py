"""Event queue for the discrete event simulator.

The simulator jumps from one event to the next instead of ticking minute by
minute. Events wait in a min heap ordered by time, and the heap is Member
1's engine.MinHeap, not a new one.

Three kinds of event:

    CONSULT_END   a doctor finishes a consult and becomes free
    EMERGENCY     a critical patient brought straight in from the gate
    ARRIVAL       a patient with a token joins the queue

The heap key is (time, kind). When several events share a minute, consult
ends come first, then emergencies, then ordinary arrivals. MinHeap breaks any
remaining tie by insertion order, so a run never depends on luck.

    push   O(log n)
    pop    O(log n)
    peek   O(1)
"""

from dataclasses import dataclass
from typing import Optional

from engine import MinHeap
from shared.models import Doctor, Patient

# The value is also the tie break order at equal times: smaller goes first.
CONSULT_END = 0
EMERGENCY = 1
ARRIVAL = 2

KIND_NAMES = {CONSULT_END: "consult_end", EMERGENCY: "emergency", ARRIVAL: "arrival"}


@dataclass
class Event:
    time: float
    kind: int
    patient: Optional[Patient] = None
    doctor: Optional[Doctor] = None

    @property
    def name(self) -> str:
        return KIND_NAMES[self.kind]


class EventQueue:
    def __init__(self) -> None:
        self._heap = MinHeap(key=lambda e: (e.time, e.kind))

    def push(self, event: Event) -> None:
        if event.kind not in KIND_NAMES:
            raise ValueError("unknown event kind %r" % (event.kind,))
        self._heap.insert(event)

    def pop(self) -> Event:
        """Remove and return the earliest event. IndexError when empty."""
        return self._heap.extract_min()

    def peek(self) -> Event:
        return self._heap.peek()

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)
