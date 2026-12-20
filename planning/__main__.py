"""python -m planning: show both planning algorithms on example data.

Prints the bottleneck of the default hospital and a follow up day where
greedy and DP choose differently.
"""

from planning.bottleneck import find_bottleneck
from planning.examples import FOLLOWUP_REQUESTS, FREE_SLOTS, hospital_graph
from planning.followups import compare_methods


def clock(minutes: float) -> str:
    return "%02d:%02d" % divmod(int(minutes), 60)


def main() -> None:
    stages, edges = hospital_graph()
    result = find_bottleneck(stages, edges)
    print("Hospital bottleneck (Edmonds Karp)")
    print("  most patients per hour:", result["max_flow"])
    print("  bottleneck stages:     ", ", ".join(result["bottleneck"]) or "none")
    for item in result["cut"]:
        label = item.get("name") or "%s -> %s" % (item["from"], item["to"])
        print("    %-14s %d per hour" % (label, item["capacity"]))
    print("  augmenting paths:      ", result["augmenting_paths"])

    widened = [dict(s, capacity=s["capacity"] * 3) if s["name"].startswith("Room") else s for s in stages]
    after = find_bottleneck(widened, edges)
    print("\nWith every consult room three times as fast:")
    print("  most patients per hour:", after["max_flow"], " bottleneck:", ", ".join(after["bottleneck"]))

    print("\nFollow up planning, same requests")
    for method, outcome in compare_methods(FOLLOWUP_REQUESTS, FREE_SLOTS).items():
        print("  %-6s %d booked, total weight %s" % (method, outcome["count"], outcome["total_weight"]))
        for b in outcome["bookings"]:
            print("         %s-%s  %-8s weight %s" % (clock(b["start"]), clock(b["end"]), b["request_id"], b["weight"]))


if __name__ == "__main__":
    main()
