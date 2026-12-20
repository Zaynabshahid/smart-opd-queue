"""python -m simulator: show the simulator on the default day.

Prints all five strategies on the same OPD day and a small doctor
assignment where greedy, LPT and brute force give different answers.
"""

from engine import STRATEGIES
from shared.models import Patient
from simulator.assignment import plan_assignment
from simulator.simulation import make_doctors, run_simulation

DAY = {"num_doctors": 3, "num_patients": 200, "seed": 42}


def main() -> None:
    print("One OPD day: %(num_doctors)d doctors, %(num_patients)d patients, seed %(seed)d" % DAY)
    print("  %-15s %9s %9s %9s %7s %7s %6s" % ("strategy", "avg wait", "max wait", "critical", "served", "unseen", "busy"))
    for strategy in STRATEGIES:
        m = run_simulation(strategy, **DAY)
        print(
            "  %-15s %9.1f %9.1f %9.1f %7d %7d %5.0f%%"
            % (strategy, m["avg_wait"], m["max_wait"], m["critical_wait"], m["patients_served"],
               m["left_unseen"], m["doctor_utilization"] * 100)
        )

    consults = [3, 3, 2, 2, 2]
    patients = [Patient(i, i, "P%d" % i, "medicine", 3, 0.0, float(c)) for i, c in enumerate(consults, 1)]
    print("\nConsults of %s minutes on 2 doctors" % ", ".join(map(str, consults)))
    for method in ("greedy", "lpt", "brute_force"):
        plan = plan_assignment(patients, make_doctors(2), 0.0, method)
        rooms = {1: [], 2: []}
        for a in plan["assignments"]:
            rooms[a["doctor_id"]].append(consults[a["patient_id"] - 1])
        print("  %-12s makespan %g   doctor 1: %s   doctor 2: %s" % (method, plan["makespan"], rooms[1], rooms[2]))


if __name__ == "__main__":
    main()
