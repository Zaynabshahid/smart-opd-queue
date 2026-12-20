"""Experiments for the simulator, with charts.

1. Approximation experiment. Many small random batches of consults are given
   to doctors with greedy list scheduling, LPT and brute force. For every
   case the makespan of greedy and LPT is divided by the optimum from brute
   force. Theory says

       greedy  <=  (2 - 1/m)      x optimum     (Graham 1966)
       lpt     <=  (4/3 - 1/(3m)) x optimum     (Graham 1969)

   and the experiment checks that no case breaks either bound.

2. Strategy sweep. run_simulation for all five strategies on the same seed,
   for a range of patient counts, to see how waits grow as the OPD fills up.

3. Strategy comparison. All five strategies on the default day
   (3 doctors, 200 patients, seed 42), the same day POST /simulate uses.

Run from the project root:

    python -m simulator.experiment            # full run, writes everything
    python -m simulator.experiment --quick    # fewer cases and sizes, for a fast check

Results go to simulator/results/ (PNG charts and CSV files). A full run with
the default folder also writes approximation.json to frontend/pages/admin/
for the admin charts page.
"""

import argparse
import csv
import json
import random
import statistics
from pathlib import Path
from typing import Dict, List

from engine import STRATEGIES
from shared.models import Patient
from simulator.assignment import makespan
from simulator.simulation import run_simulation

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = Path(__file__).resolve().parent / "results"
FRONTEND_JSON = ROOT / "frontend" / "pages" / "admin" / "approximation.json"

FULL_CASES = 500
QUICK_CASES = 40
FULL_SIZES = [25, 50, 75, 100, 150, 200, 250, 300, 400]
QUICK_SIZES = [25, 100, 200]

# Small enough for brute force: 2 to 4 doctors, 4 to 9 patients, and never
# more than this many assignments to try in one case.
MIN_DOCTORS, MAX_DOCTORS = 2, 4
MIN_PATIENTS, MAX_PATIENTS = 4, 9
MAX_CASE_SIZE = 70_000
CONSULT_RANGE = (2, 30)  # whole minutes

COMPARE_DAY = {"num_doctors": 3, "num_patients": 200, "seed": 42}
EPSILON = 1e-9


def greedy_bound(m: int) -> float:
    return 2 - 1 / m


def lpt_bound(m: int) -> float:
    return 4 / 3 - 1 / (3 * m)


# ----- 1. approximation experiment -------------------------------------------


def random_case(rng: random.Random):
    m = rng.randint(MIN_DOCTORS, MAX_DOCTORS)
    n = rng.randint(MIN_PATIENTS, MAX_PATIENTS)
    while m ** n > MAX_CASE_SIZE:
        n -= 1
    patients = [
        Patient(i, i, "P%d" % i, "medicine", 3, 0.0, float(rng.randint(*CONSULT_RANGE)))
        for i in range(1, n + 1)
    ]
    return m, patients


def approximation_experiment(cases: int = FULL_CASES, seed: int = 2024) -> List[dict]:
    """One row per random case, with the three makespans and both ratios."""
    rng = random.Random(seed)
    rows = []
    for case in range(1, cases + 1):
        m, patients = random_case(rng)
        optimum = makespan(patients, m, "brute_force")
        greedy = makespan(patients, m, "greedy")
        lpt = makespan(patients, m, "lpt")
        rows.append(
            {
                "case": case,
                "doctors": m,
                "patients": len(patients),
                "consults": " ".join("%g" % p.est_consult_mins for p in patients),
                "optimal": optimum,
                "greedy": greedy,
                "lpt": lpt,
                "greedy_ratio": round(greedy / optimum, 4),
                "lpt_ratio": round(lpt / optimum, 4),
                "greedy_bound": round(greedy_bound(m), 4),
                "lpt_bound": round(lpt_bound(m), 4),
            }
        )
    return rows


def summarise(rows: List[dict], seed: int) -> dict:
    """Worst and average ratio per method, and whether every case kept its bound."""
    out = {"cases": len(rows), "seed": seed, "doctors": [MIN_DOCTORS, MAX_DOCTORS],
           "patients": [MIN_PATIENTS, MAX_PATIENTS]}
    for method, bound in (("greedy", greedy_bound), ("lpt", lpt_bound)):
        ratios = [r[method] / r["optimal"] for r in rows]
        worst = max(rows, key=lambda r: (r[method] / r["optimal"], -r["case"]))
        out[method] = {
            "worst_ratio": round(max(ratios), 4),
            "average_ratio": round(statistics.mean(ratios), 4),
            "optimal_cases": sum(1 for x in ratios if x <= 1 + EPSILON),
            "within_bound": all(r[method] <= bound(r["doctors"]) * r["optimal"] + EPSILON for r in rows),
            "worst_case": {k: worst[k] for k in ("case", "doctors", "consults", "optimal", method)},
        }
    out["greedy"]["bound"] = "2 - 1/m"
    out["lpt"]["bound"] = "4/3 - 1/(3m)"
    return out


# ----- 2 and 3. strategies -----------------------------------------------------


def strategy_sweep(sizes: List[int], num_doctors: int = 3, seed: int = 42) -> List[dict]:
    rows = []
    for n in sizes:
        for strategy in STRATEGIES:
            rows.append({"num_patients": n, **run_simulation(strategy, num_doctors, n, seed)})
    return rows


def strategy_comparison() -> List[dict]:
    return [run_simulation(s, **COMPARE_DAY) for s in STRATEGIES]


# ----- files -------------------------------------------------------------------


def write_csv(rows: List[dict], path: Path) -> None:
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def approximation_json(rows: List[dict], summary: dict) -> dict:
    """What the admin charts page needs: the summary and every ratio."""
    return {
        "summary": summary,
        "cases": [
            {k: r[k] for k in ("case", "doctors", "patients", "greedy_ratio", "lpt_ratio")} for r in rows
        ],
    }


# ----- charts ------------------------------------------------------------------

# Same style as engine/benchmark.py: slots 1 to 3 of its palette, then two more.
COLORS = {
    "fcfs": "#257de0",
    "sjf": "#f47230",
    "priority": "#00b894",
    "priority_aging": "#8e5bd0",
    "smith": "#e0457b",
}
LABELS = {
    "fcfs": "FCFS",
    "sjf": "SJF",
    "priority": "Priority",
    "priority_aging": "Priority + aging",
    "smith": "Smith's rule",
}
METRIC_TITLES = {
    "avg_wait": "Average wait (min)",
    "max_wait": "Longest wait (min)",
    "critical_wait": "Critical patients' wait (min)",
    "left_unseen": "Left unseen",
    "doctor_utilization": "Doctor utilization",
    "patients_served": "Patients served",
}
INK = "#191919"
INK_SOFT = "#666666"
GRID = "#e6e6e6"


def _pyplot():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def _style(ax, title, xlabel=None, ylabel=None):
    ax.set_title(title, loc="left", fontsize=11, color=INK, fontweight="bold")
    if xlabel:
        ax.set_xlabel(xlabel, color=INK_SOFT)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK_SOFT)
    ax.grid(True, axis="y", color=GRID, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK_SOFT, labelsize=9)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#b5b5b5")


def plot_sweep(rows: List[dict], path: Path, num_doctors: int = 3) -> None:
    plt = _pyplot()
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.0), facecolor="white")
    for ax, metric in zip(axes, ("avg_wait", "critical_wait")):
        for strategy in STRATEGIES:
            pts = sorted((r["num_patients"], r[metric]) for r in rows if r["strategy"] == strategy)
            ax.plot(
                [p[0] for p in pts], [p[1] for p in pts], color=COLORS[strategy], marker="o", markersize=5,
                linewidth=2, label=LABELS[strategy], markeredgecolor="white", markeredgewidth=1, zorder=3,
            )
        _style(ax, METRIC_TITLES[metric], "Patients in the day", "Minutes")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=5, frameon=False, fontsize=9,
               labelcolor=INK_SOFT, bbox_to_anchor=(0.5, 0.0))
    fig.suptitle("Waiting time as the OPD gets busier (%d doctors, same seed for every strategy)" % num_doctors,
                 x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.tight_layout(rect=(0, 0.07, 1, 0.93))
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def plot_comparison(rows: List[dict], path: Path) -> None:
    plt = _pyplot()
    metrics = ["avg_wait", "max_wait", "critical_wait", "left_unseen", "doctor_utilization", "patients_served"]
    fig, axes = plt.subplots(2, 3, figsize=(13.5, 7.2), facecolor="white")
    names = [r["strategy"] for r in rows]
    for ax, metric in zip(axes.flat, metrics):
        values = [r[metric] for r in rows]
        bars = ax.bar(range(len(rows)), values, color=[COLORS[n] for n in names], width=0.65, zorder=3)
        for bar, v in zip(bars, values):
            label = "%.0f%%" % (v * 100) if metric == "doctor_utilization" else "%g" % round(v, 1)
            ax.annotate(label, (bar.get_x() + bar.get_width() / 2, bar.get_height()), xytext=(0, 3),
                        textcoords="offset points", ha="center", fontsize=8, color=INK)
        ax.set_xticks(range(len(rows)))
        ax.set_xticklabels([LABELS[n] for n in names], rotation=20, ha="right")
        _style(ax, METRIC_TITLES[metric])
        ax.margins(y=0.15)
    fig.suptitle(
        "All five strategies on the same day (%(num_doctors)d doctors, %(num_patients)d patients, seed %(seed)d)"
        % COMPARE_DAY, x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold",
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def plot_approximation(rows: List[dict], summary: dict, path: Path) -> None:
    plt = _pyplot()
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.0), facecolor="white", sharey=True)
    panels = [
        ("greedy", "Greedy list scheduling", 2.0, "2x bound", "#257de0"),
        ("lpt", "LPT (longest first, then greedy)", 4 / 3, "4/3 bound", "#f47230"),
    ]
    for ax, (method, title, bound, bound_label, color) in zip(axes, panels):
        ratios = sorted((r["%s_ratio" % method] for r in rows), reverse=True)
        ax.scatter(range(1, len(ratios) + 1), ratios, s=10, color=color, zorder=3, label="ratio in one case")
        ax.axhline(bound, color="#dc2626", linestyle=(0, (4, 3)), linewidth=1.4, label=bound_label, zorder=2)
        ax.axhline(1.0, color=INK_SOFT, linewidth=0.8, zorder=2)
        s = summary[method]
        ax.text(0.98, 0.72, "worst %.3f, average %.3f\noptimal in %d of %d cases"
                % (s["worst_ratio"], s["average_ratio"], s["optimal_cases"], summary["cases"]),
                transform=ax.transAxes, ha="right", va="top", fontsize=9, color=INK)
        _style(ax, title, "Cases, sorted from worst ratio to best", "Makespan / optimal makespan")
        ax.legend(loc="center right", bbox_to_anchor=(1.0, 0.5), frameon=False, fontsize=9, labelcolor=INK_SOFT)
    axes[0].set_ylim(0.95, 2.1)
    fig.suptitle("Approximation ratio against brute force on %d small random cases" % summary["cases"],
                 x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


# ----- command line --------------------------------------------------------------


def run_all(out: Path, cases: int, sizes: List[int], seed: int, frontend_json: Path = None) -> Dict[str, object]:
    out.mkdir(parents=True, exist_ok=True)
    approx = approximation_experiment(cases, seed)
    summary = summarise(approx, seed)
    sweep = strategy_sweep(sizes)
    compare = strategy_comparison()

    write_csv(approx, out / "approximation.csv")
    write_csv(sweep, out / "strategy_sweep.csv")
    write_csv(compare, out / "strategy_comparison.csv")
    data = approximation_json(approx, summary)
    (out / "approximation.json").write_text(json.dumps(data, indent=1))
    if frontend_json is not None:
        frontend_json.parent.mkdir(parents=True, exist_ok=True)
        frontend_json.write_text(json.dumps(data, indent=1))

    plot_sweep(sweep, out / "wait_vs_patients.png")
    plot_comparison(compare, out / "strategy_comparison.png")
    plot_approximation(approx, summary, out / "approximation.png")
    return {"summary": summary, "sweep": sweep, "comparison": compare}


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--quick", action="store_true", help="fewer cases and sizes")
    parser.add_argument("--cases", type=int, default=None, help="random cases for the approximation experiment")
    parser.add_argument("--seed", type=int, default=2024)
    parser.add_argument("--out", type=Path, default=OUTPUT_DIR, help="output folder")
    args = parser.parse_args(argv)

    cases = args.cases or (QUICK_CASES if args.quick else FULL_CASES)
    sizes = QUICK_SIZES if args.quick else FULL_SIZES
    # Only a full run into the default folder updates the admin page's data.
    frontend = FRONTEND_JSON if (args.out == OUTPUT_DIR and not args.quick) else None
    result = run_all(args.out, cases, sizes, args.seed, frontend)

    s = result["summary"]
    for method in ("greedy", "lpt"):
        m = s[method]
        print("%-6s worst %.4f  average %.4f  optimal in %d of %d  within %s bound: %s"
              % (method, m["worst_ratio"], m["average_ratio"], m["optimal_cases"], s["cases"],
                 m["bound"], "yes" if m["within_bound"] else "NO"))
    print("wrote charts and CSV files to", args.out)
    if frontend:
        print("updated", frontend)
    return result


if __name__ == "__main__":
    main()
