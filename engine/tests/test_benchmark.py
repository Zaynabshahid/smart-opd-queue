import random

import pytest

from engine import benchmark


@pytest.mark.parametrize("cls", benchmark.STRUCTURES)
def test_every_structure_extracts_in_sorted_order(cls):
    rng = random.Random(2)
    keys = [rng.random() for _ in range(300)]
    queue = cls(keys)
    extra = [rng.random() for _ in range(50)]
    for key in extra:
        queue.insert(key)
    out = [queue.extract_min() for _ in range(350)]
    assert out == sorted(keys + extra)


def test_quick_run_writes_csv_and_plot(tmp_path):
    benchmark.main(["--quick", "--out", str(tmp_path)])
    lines = (tmp_path / "results.csv").read_text().strip().splitlines()
    assert lines[0] == "structure,operation,n,microseconds_per_op"
    # 3 structures x 2 operations x 3 sizes
    assert len(lines) - 1 == 18
    assert (tmp_path / "benchmark.png").stat().st_size > 10_000


def test_linear_structures_slow_down_as_n_grows():
    rows = benchmark.run_benchmark([200, 20000], repeats=3, verbose=False)
    _, unsorted_extract = benchmark.series(rows, "Unsorted list", "extract")
    _, sorted_insert = benchmark.series(rows, "Sorted array", "insert")
    # 100 times more items should cost clearly more for the O(n) operations.
    assert unsorted_extract[1] > 5 * unsorted_extract[0]
    assert sorted_insert[1] > 3 * sorted_insert[0]
