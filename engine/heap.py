"""Binary min heap written from scratch (no heapq).

The heap is stored in a flat list. For the entry at index i:

    parent       (i - 1) // 2
    left child   2 * i + 1
    right child  2 * i + 2

Every entry is a tuple (key, seq, item). The sequence number is unique and
increases with every insert, so two items with equal keys leave the heap in
the order they went in, and the item itself is never compared.

Complexity (n = number of items)

    insert        O(log n)
    extract_min   O(log n)
    peek          O(1)
    heapify       O(n)         bottom up construction (Floyd)
    remove        O(log n)     needs an ident function, see below
    __contains__  O(1)         needs an ident function

If an ident function is given (for example lambda p: p.id) the heap keeps a
dictionary from ident to array index. That is what lets a patient be pulled
out of the middle of the queue in O(log n), for example when the nurse
changes the triage level.
"""

from typing import Any, Callable, Iterable, Iterator, Optional


class MinHeap:
    def __init__(
        self,
        items: Iterable[Any] = (),
        key: Optional[Callable[[Any], Any]] = None,
        ident: Optional[Callable[[Any], Any]] = None,
    ):
        self._key = key if key is not None else (lambda x: x)
        self._ident = ident
        self._a: list = []
        self._pos: dict = {}
        self._seq = 0
        self.heapify(items)

    # ----- size and inspection -------------------------------------------

    def __len__(self) -> int:
        return len(self._a)

    def __bool__(self) -> bool:
        return bool(self._a)

    def __contains__(self, ident: Any) -> bool:
        self._need_ident()
        return ident in self._pos

    def __iter__(self) -> Iterator[Any]:
        """Items in heap order (not sorted). Use sorted_items for that."""
        return (entry[2] for entry in self._a)

    def peek(self) -> Any:
        if not self._a:
            raise IndexError("peek from an empty heap")
        return self._a[0][2]

    def get(self, ident: Any) -> Any:
        self._need_ident()
        return self._a[self._pos[ident]][2]

    # ----- operations ----------------------------------------------------

    def insert(self, item: Any) -> None:
        entry = self._entry(item)
        if self._ident is not None and self._ident(item) in self._pos:
            raise ValueError("item %r is already in the heap" % (self._ident(item),))
        self._a.append(entry)
        i = len(self._a) - 1
        if self._ident is not None:
            self._pos[self._ident(item)] = i
        self._sift_up(i)

    def extract_min(self) -> Any:
        if not self._a:
            raise IndexError("extract from an empty heap")
        return self._remove_at(0)

    def remove(self, ident: Any) -> Any:
        """Remove and return the item with this ident. KeyError if absent."""
        self._need_ident()
        return self._remove_at(self._pos[ident])

    def heapify(self, items: Iterable[Any]) -> None:
        """Replace the contents with items and build the heap in O(n).

        Entries are placed in arbitrary order first, then every internal
        node is sifted down starting from the last one. Most nodes sit near
        the leaves and move only a few levels, which is why the total work
        is linear and not n log n.
        """
        entries = [self._entry(item) for item in items]
        pos = {}
        if self._ident is not None:
            for i, entry in enumerate(entries):
                ident = self._ident(entry[2])
                if ident in pos:
                    raise ValueError("item %r appears twice" % (ident,))
                pos[ident] = i
        self._a = entries
        self._pos = pos
        for i in range(len(self._a) // 2 - 1, -1, -1):
            self._sift_down(i)

    def sorted_items(self) -> list:
        """All items from smallest to largest without changing the heap.

        Works on a copy, so it costs O(n log n). Used for showing the queue.
        """
        copy = MinHeap(key=self._key)
        copy._a = list(self._a)
        copy._seq = self._seq
        out = []
        while copy._a:
            out.append(copy._remove_at(0))
        return out

    def is_valid(self) -> bool:
        """True if the heap property and the position index both hold."""
        for i in range(1, len(self._a)):
            if self._a[i] < self._a[(i - 1) // 2]:
                return False
        if self._ident is not None:
            if len(self._pos) != len(self._a):
                return False
            for i, entry in enumerate(self._a):
                if self._pos.get(self._ident(entry[2])) != i:
                    return False
        return True

    # ----- internals -----------------------------------------------------

    def _need_ident(self) -> None:
        if self._ident is None:
            raise TypeError("this heap was built without an ident function")

    def _entry(self, item: Any) -> tuple:
        self._seq += 1
        return (self._key(item), self._seq, item)

    def _swap(self, i: int, j: int) -> None:
        a = self._a
        a[i], a[j] = a[j], a[i]
        if self._ident is not None:
            self._pos[self._ident(a[i][2])] = i
            self._pos[self._ident(a[j][2])] = j

    def _sift_up(self, i: int) -> None:
        a = self._a
        while i > 0:
            parent = (i - 1) // 2
            if a[i] < a[parent]:
                self._swap(i, parent)
                i = parent
            else:
                break

    def _sift_down(self, i: int) -> None:
        a = self._a
        n = len(a)
        while True:
            left = 2 * i + 1
            right = left + 1
            smallest = i
            if left < n and a[left] < a[smallest]:
                smallest = left
            if right < n and a[right] < a[smallest]:
                smallest = right
            if smallest == i:
                break
            self._swap(i, smallest)
            i = smallest

    def _remove_at(self, i: int) -> Any:
        """Remove the entry at index i by moving the last entry into its place.

        The moved entry may need to go up or down, never both.
        """
        a = self._a
        last = len(a) - 1
        item = a[i][2]
        if i != last:
            self._swap(i, last)
        a.pop()
        if self._ident is not None:
            del self._pos[self._ident(item)]
        if i < len(a):
            self._sift_down(i)
            self._sift_up(i)
        return item
