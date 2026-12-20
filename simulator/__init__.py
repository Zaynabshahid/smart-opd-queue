"""OPD day simulator (Member 2).

    generate_day(num_patients, seed)                      one realistic OPD day of patients
    simulate_day(strategy, num_doctors, patients)         run that day through the real engine
    run_simulation(strategy, num_doctors, num_patients, seed)   the metrics of one day
    assign_doctor(patient, doctors, now, method)          greedy, lpt or brute_force, one patient
    plan_assignment(patients, doctors, now, method)       the same three methods on a batch

The backend picks up run_simulation automatically through
backend/integrations.py.
"""

from simulator.assignment import METHODS, assign_doctor, plan_assignment
from simulator.arrivals import SimPatient, generate_day
from simulator.simulation import METRIC_KEYS, compute_metrics, run_simulation, simulate_day

__all__ = [
    "METHODS",
    "METRIC_KEYS",
    "SimPatient",
    "assign_doctor",
    "compute_metrics",
    "generate_day",
    "plan_assignment",
    "run_simulation",
    "simulate_day",
]
