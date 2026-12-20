"""Planning algorithms for the OPD (Member 3).

    find_bottleneck(stages, edges)                    max flow and min cut
    plan_followups(requests, free_slots, method)      greedy or dp

The backend picks these up automatically through backend/integrations.py.
"""

from planning.bottleneck import find_bottleneck
from planning.followups import (
    METHODS,
    activity_selection,
    compare_methods,
    knapsack,
    plan_followups,
    weighted_interval_scheduling,
    weighted_interval_table,
)
from planning.maxflow import FlowNetwork, max_flow_min_cut

__all__ = [
    "FlowNetwork",
    "METHODS",
    "activity_selection",
    "compare_methods",
    "find_bottleneck",
    "knapsack",
    "max_flow_min_cut",
    "plan_followups",
    "weighted_interval_scheduling",
    "weighted_interval_table",
]
