"""Find the bottleneck of the hospital with max flow and min cut.

The hospital is a graph of stages: Entry, Parchi, Triage, the consult rooms,
Lab, Pharmacy and Exit. Each stage can handle a number of patients per hour,
so the capacities sit on the nodes, not on the edges. Max flow needs edge
capacities, so every stage X is split in two:

    X:in  --(capacity of X)-->  X:out

and every corridor X -> Y becomes X:out -> Y:in with unlimited capacity
(unless the edge carries its own capacity). A patient flowing through X must
cross the inner edge, so at most capacity(X) patients per hour get through.

The maximum flow from Entry to Exit is the most patients per hour the whole
OPD can serve. The minimum cut names the cheapest set of stages (and
capacity limited corridors) whose capacities add up to that number: making
any other stage faster does not help at all. That set is the bottleneck.

Input, as built by backend/hospital.py:

    stages  [{"name": "Lab", "capacity": 30}, ...]   capacity None = no limit
    edges   [["Lab", "Pharmacy"], ...]               or [from, to, capacity]
"""

from typing import Dict, List, Optional, Sequence

from planning.maxflow import FlowNetwork


def _inside(name: str) -> str:
    return name + ":in"


def _outside(name: str) -> str:
    return name + ":out"


def _number(value):
    """Show 31.0 as 31, so integer capacities give an integer answer."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _parse_edges(edges: Sequence, names: Dict[str, dict]) -> List[tuple]:
    parsed = []
    for edge in edges:
        if isinstance(edge, dict):
            u, v, cap = edge.get("from"), edge.get("to"), edge.get("capacity")
        elif isinstance(edge, (list, tuple)) and len(edge) in (2, 3):
            u, v = edge[0], edge[1]
            cap = edge[2] if len(edge) == 3 else None
        else:
            raise ValueError("an edge must be [from, to] or [from, to, capacity], got %r" % (edge,))
        for end in (u, v):
            if end not in names:
                raise ValueError("edge %r -> %r names an unknown stage %r" % (u, v, end))
        if cap is not None and cap < 0:
            raise ValueError("edge %r -> %r has a negative capacity" % (u, v))
        parsed.append((u, v, cap))
    return parsed


def find_bottleneck(
    stages: List[dict],
    edges: List,
    source: Optional[str] = None,
    sink: Optional[str] = None,
) -> dict:
    """Max flow from source to sink and the min cut that limits it.

    source and sink default to the stages named Entry and Exit, or the first
    and last stage when there are no such names.

    Returns
        max_flow       patients per hour the OPD can serve
        cut_edges      corridors [from, to] leaving the source side of the cut
        bottleneck     names of the stages whose capacity is cut
        cut            every cut item with its capacity; they add up to max_flow
        source_side    stages on the source side of the cut
        flows          patients per hour on each corridor
        stage_flow     patients per hour through each stage
        augmenting_paths  number of BFS augmentations Edmonds Karp needed
    """
    if not stages:
        raise ValueError("the hospital graph has no stages")
    names: Dict[str, dict] = {}
    for stage in stages:
        name = stage.get("name")
        if not name:
            raise ValueError("every stage needs a name")
        if name in names:
            raise ValueError("stage %r appears twice" % name)
        cap = stage.get("capacity")
        if cap is not None and cap < 0:
            raise ValueError("stage %r has a negative capacity" % name)
        names[name] = stage

    source = source or ("Entry" if "Entry" in names else stages[0]["name"])
    sink = sink or ("Exit" if "Exit" in names else stages[-1]["name"])
    for end in (source, sink):
        if end not in names:
            raise ValueError("unknown stage %r" % end)
    if source == sink:
        raise ValueError("source and sink must be different stages")

    corridors = _parse_edges(edges, names)

    # "Unlimited" must be larger than any cut that could ever be chosen.
    finite = [s["capacity"] for s in stages if s.get("capacity") is not None]
    finite += [cap for _, _, cap in corridors if cap is not None]
    unlimited = sum(finite) + 1

    network = FlowNetwork()
    stage_edge = {}
    for name, stage in names.items():
        cap = stage.get("capacity")
        stage_edge[name] = network.add_edge(_inside(name), _outside(name), unlimited if cap is None else cap)
    corridor_edge = []
    for u, v, cap in corridors:
        corridor_edge.append(network.add_edge(_outside(u), _inside(v), unlimited if cap is None else cap))

    value = network.max_flow(_inside(source), _outside(sink))
    side = network.source_side(_inside(source))

    bottleneck, cut = [], []
    for name, edge in stage_edge.items():
        if _inside(name) in side and _outside(name) not in side:
            bottleneck.append(name)
            cut.append({"kind": "stage", "name": name, "capacity": _number(network.capacity_of(edge))})
    for (u, v, cap), edge in zip(corridors, corridor_edge):
        if _outside(u) in side and _inside(v) not in side:
            cut.append({"kind": "edge", "from": u, "to": v, "capacity": _number(network.capacity_of(edge))})

    # A stage belongs to the source side when patients can still reach it.
    source_side = [name for name in names if _inside(name) in side]
    cut_edges = [[u, v] for u, v, _ in corridors if u in source_side and v not in source_side]

    return {
        "max_flow": _number(value),
        "cut_edges": cut_edges,
        "bottleneck": bottleneck,
        "cut": cut,
        "source_side": source_side,
        "flows": [
            {"from": u, "to": v, "flow": _number(network.flow_on(edge))}
            for (u, v, _), edge in zip(corridors, corridor_edge)
        ],
        "stage_flow": {name: _number(network.flow_on(edge)) for name, edge in stage_edge.items()},
        "augmenting_paths": len(network.augmenting_paths),
    }
