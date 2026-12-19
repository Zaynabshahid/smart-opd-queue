"""Benchmark: binary heap vs unsorted list vs sorted array as a priority queue.

For every size n the structure is filled with n random keys, then a batch of
k inserts and a batch of k extract-min calls are timed. The cost per
operation is the batch time divided by k, and the median of several
repeats is kept so a stray slow run does not distort the picture.

    structure       insert              extract min
    --------------  ------------------  ------------------
    binary heap     O(log n)            O(log n)
    unsorted list   O(1)  append        O(n)  scan for the minimum
    sorted array    O(n)  shift         O(1)  pop from the end

The sorted array is kept in descending order so the smallest key sits at the
end of the list and can be popped in constant time. Finding the insert
position uses binary search, but moving the elements over is still linear.

Run from the project root:

    python -m engine.benchmark            # sizes 100 to 100000, writes results
    python -m engine.benchmark --quick    # small sizes, for a fast check

Results go to engine/benchmarks/ as results.csv and benchmark.png.
"""

import argparse
import bisect
import csv
import gc
import math
import random
import statistics
import time
from pathlib import Path
from typing import Callable, Dict, List

from engine.heap import MinHeap

OUTPUT_DIR = Path(__file__).resolve().parent / "benchmarks"

FULL_SIZES = [100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000]
QUICK_SIZES = [100, 500, 2000]


# ----- the three structures ---------------------------------------------------


class HeapQueue:
    label = "Binary heap"
    insert_class = "O(log n)"
    extract_class = "O(log n)"

    def __init__(self, keys: List[float]):
        self._h = MinHeap(keys)

    def insert(self, key: float) -> None:
        self._h.insert(key)

    def extract_min(self) -> float:
        return self._h.extract_min()


class UnsortedListQueue:
    label = "Unsorted list"
    insert_class = "O(1)"
    extract_class = "O(n)"

    def __init__(self, keys: List[float]):
        self._a = list(keys)

    def insert(self, key: float) -> None:
        self._a.append(key)

    def extract_min(self) -> float:
        a = self._a
        i = a.index(min(a))
        smallest = a[i]
        a[i] = a[-1]  # fill the hole with the last element, no shifting
        a.pop()
        return smallest


class SortedArrayQueue:
    label = "Sorted array"
    insert_class = "O(n)"
    extract_class = "O(1)"

    def __init__(self, keys: List[float]):
        self._a = sorted((-k for k in keys))  # negated: ascending = descending keys

    def insert(self, key: float) -> None:
        bisect.insort(self._a, -key)

    def extract_min(self) -> float:
        return -self._a.pop()


STRUCTURES = [HeapQueue, UnsortedListQueue, SortedArrayQueue]

GROWTH: Dict[str, Callable[[float], float]] = {
    "O(1)": lambda n: 1.0,
    "O(log n)": lambda n: math.log2(n),
    "O(n)": lambda n: float(n),
}


# ----- timing ----------------------------------------------------------------


def batch_size(n: int) -> int:
    """Operations per timing batch. Large sizes use fewer, because a single
    linear operation on 100000 items already takes a noticeable time."""
    return max(20, min(1000, n // 10, 2_000_000 // n))


def time_structure(cls, n: int, repeats: int, rng: random.Random) -> Dict[str, float]:
    """Median microseconds per insert and per extract at size n.

    One round is k inserts followed by k extracts, which brings the size back
    to n. Small sizes run several rounds so that each measurement covers
    around two thousand operations and timer noise averages out.
    """
    k = batch_size(n)
    rounds = max(1, min(100, 2_000_000 // (n * k)))
    insert_runs, extract_runs = [], []
    for _ in range(repeats):
        # Build n + k keys and take k out again. The underlying list keeps the
        # spare capacity, so the timed inserts never pay for a one-off resize.
        queue = cls([rng.random() for _ in range(n + k)])
        for _ in range(k):
            queue.extract_min()

        insert_total = extract_total = 0.0
        gc.collect()
        gc.disable()
        try:
            for _ in range(rounds):
                new_keys = [rng.random() for _ in range(k)]
                start = time.perf_counter()
                for key in new_keys:
                    queue.insert(key)
                insert_total += time.perf_counter() - start

                start = time.perf_counter()
                for _ in range(k):
                    queue.extract_min()
                extract_total += time.perf_counter() - start
        finally:
            gc.enable()
        insert_runs.append(insert_total / (rounds * k) * 1e6)
        extract_runs.append(extract_total / (rounds * k) * 1e6)
    return {
        "insert": statistics.median(insert_runs),
        "extract": statistics.median(extract_runs),
    }


def run_benchmark(sizes: List[int], repeats: int, seed: int = 2024, verbose: bool = True):
    rng = random.Random(seed)
    rows = []
    for n in sizes:
        for cls in STRUCTURES:
            result = time_structure(cls, n, repeats, rng)
            for op in ("insert", "extract"):
                rows.append(
                    {
                        "structure": cls.label,
                        "operation": op,
                        "n": n,
                        "microseconds_per_op": result[op],
                    }
                )
        if verbose:
            print("n = %-7d done" % n, flush=True)
    return rows


def write_csv(rows, path: Path) -> None:
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["structure", "operation", "n", "microseconds_per_op"]
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "microseconds_per_op": "%.4f" % row["microseconds_per_op"]})


def series(rows, structure: str, operation: str):
    pts = sorted(
        (r["n"], r["microseconds_per_op"])
        for r in rows
        if r["structure"] == structure and r["operation"] == operation
    )
    return [p[0] for p in pts], [p[1] for p in pts]


# ----- plotting --------------------------------------------------------------

# Categorical slots 1 to 3 of the validated reference palette (light surface).
COLORS = {"Binary heap": "#257de0", "Unsorted list": "#f47230", "Sorted array": "#00b894"}
MARKERS = {"Binary heap": "o", "Unsorted list": "s", "Sorted array": "^"}
INK = "#191919"
INK_SOFT = "#666666"
GRID = "#e6e6e6"


def plot(rows, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), facecolor="white")
    panels = [("insert", "Insert", "insert_class"), ("extract", "Extract min", "extract_class")]

    for ax, (op, title, class_attr) in zip(axes, panels):
        for cls in STRUCTURES:
            ns, ys = series(rows, cls.label, op)
            color = COLORS[cls.label]
            ax.plot(
                ns, ys, color=color, marker=MARKERS[cls.label], markersize=6,
                linewidth=2, label=cls.label, zorder=3,
                markeredgecolor="white", markeredgewidth=1,
            )
            # Theoretical curve scaled to touch the measurement at the middle size.
            growth = GROWTH[getattr(cls, class_attr)]
            anchor = len(ns) // 2
            scale = ys[anchor] / growth(ns[anchor])
            ax.plot(
                ns, [scale * growth(n) for n in ns], color=color, linestyle=(0, (4, 3)),
                linewidth=1.3, alpha=0.9, zorder=2,
            )
            ax.annotate(
                "%s %s" % (cls.label, getattr(cls, class_attr)),
                xy=(ns[-1], ys[-1]), xytext=(6, 0), textcoords="offset points",
                color=INK, fontsize=9, va="center", annotation_clip=False,
            )

        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="bold")
        ax.set_xlabel("Number of patients in the queue (n)", color=INK_SOFT)
        ax.set_ylabel("Microseconds per operation", color=INK_SOFT)
        ax.grid(True, which="major", color=GRID, linewidth=0.8, zorder=0)
        ax.set_axisbelow(True)
        ax.tick_params(colors=INK_SOFT, labelsize=9)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#b5b5b5")
        ax.margins(x=0.02)
        ax.set_xlim(right=ax.get_xlim()[1] * 4.5)  # room for the end labels

    from matplotlib.lines import Line2D

    handles, labels = axes[0].get_legend_handles_labels()
    handles.append(Line2D([0], [0], color=INK_SOFT, linestyle=(0, (4, 3)), linewidth=1.3))
    labels.append("Theoretical growth, scaled to the measurement at the middle size")
    fig.legend(
        handles, labels, loc="lower center", ncol=4, frameon=False, fontsize=9,
        labelcolor=INK_SOFT, bbox_to_anchor=(0.5, 0.0),
    )
    fig.suptitle(
        "Priority queue operations: measured cost against theory (log scale on both axes)",
        x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold",
    )
    fig.tight_layout(rect=(0, 0.07, 1, 0.93))
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


# ----- command line ----------------------------------------------------------


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help="use a few small sizes")
    parser.add_argument("--repeats", type=int, default=7, help="runs per point, median kept")
    parser.add_argument("--seed", type=int, default=2024)
    parser.add_argument("--out", type=Path, default=OUTPUT_DIR, help="output folder")
    args = parser.parse_args(argv)

    sizes = QUICK_SIZES if args.quick else FULL_SIZES
    repeats = 3 if args.quick else args.repeats
    rows = run_benchmark(sizes, repeats, args.seed)

    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(rows, args.out / "results.csv")
    plot(rows, args.out / "benchmark.png")
    print("wrote results.csv and benchmark.png")


if __name__ == "__main__":
    main()
