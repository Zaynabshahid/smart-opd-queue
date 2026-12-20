import csv
import json

from engine import STRATEGIES
from simulator import experiment
from simulator.__main__ import main as show_main
from simulator.simulation import METRIC_KEYS, run_simulation


def test_every_case_keeps_its_bound_and_is_never_better_than_optimal():
    rows = experiment.approximation_experiment(cases=60, seed=7)
    for r in rows:
        assert r["greedy"] >= r["optimal"] and r["lpt"] >= r["optimal"]
        assert r["greedy"] <= experiment.greedy_bound(r["doctors"]) * r["optimal"] + 1e-9
        assert r["lpt"] <= experiment.lpt_bound(r["doctors"]) * r["optimal"] + 1e-9
        assert experiment.MIN_DOCTORS <= r["doctors"] <= experiment.MAX_DOCTORS
        assert r["patients"] <= experiment.MAX_PATIENTS


def test_experiment_is_repeatable():
    assert experiment.approximation_experiment(20, 3) == experiment.approximation_experiment(20, 3)


def test_summary_matches_the_rows():
    rows = experiment.approximation_experiment(cases=50, seed=1)
    summary = experiment.summarise(rows, 1)
    assert summary["cases"] == 50
    for method in ("greedy", "lpt"):
        ratios = [r[method] / r["optimal"] for r in rows]
        assert summary[method]["worst_ratio"] == round(max(ratios), 4)
        assert summary[method]["within_bound"] is True
        assert 1 <= summary[method]["average_ratio"] <= summary[method]["worst_ratio"]
    # LPT is the better of the two on average
    assert summary["lpt"]["average_ratio"] <= summary["greedy"]["average_ratio"]


def test_bounds():
    assert experiment.greedy_bound(1) == 1 and experiment.greedy_bound(2) == 1.5
    assert abs(experiment.lpt_bound(1) - 1) < 1e-12 and abs(experiment.lpt_bound(2) - 7 / 6) < 1e-12


def test_every_metric_has_a_chart_title():
    assert set(experiment.METRIC_TITLES) == set(METRIC_KEYS) - {"strategy"}


def test_quick_run_writes_every_chart_and_csv(tmp_path):
    result = experiment.main(["--quick", "--out", str(tmp_path)])
    for name in ("wait_vs_patients.png", "strategy_comparison.png", "approximation.png"):
        assert (tmp_path / name).stat().st_size > 10_000
    with open(tmp_path / "approximation.csv") as f:
        approx = list(csv.DictReader(f))
    assert len(approx) == experiment.QUICK_CASES
    with open(tmp_path / "strategy_sweep.csv") as f:
        sweep = list(csv.DictReader(f))
    assert len(sweep) == len(experiment.QUICK_SIZES) * len(STRATEGIES)
    with open(tmp_path / "strategy_comparison.csv") as f:
        compare = list(csv.DictReader(f))
    assert [r["strategy"] for r in compare] == list(STRATEGIES)

    data = json.loads((tmp_path / "approximation.json").read_text())
    assert data["summary"] == result["summary"]
    assert len(data["cases"]) == experiment.QUICK_CASES


def test_csv_numbers_match_run_simulation(tmp_path):
    experiment.main(["--quick", "--out", str(tmp_path)])
    with open(tmp_path / "strategy_comparison.csv") as f:
        for row in csv.DictReader(f):
            real = run_simulation(row["strategy"], **experiment.COMPARE_DAY)
            assert float(row["avg_wait"]) == real["avg_wait"]
            assert int(row["left_unseen"]) == real["left_unseen"]


def test_python_dash_m_simulator_prints_a_comparison(capsys):
    show_main()
    out = capsys.readouterr().out
    for strategy in STRATEGIES:
        assert strategy in out
    assert "brute_force  makespan 6" in out
    assert "lpt          makespan 7" in out
