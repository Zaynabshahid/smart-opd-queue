import itertools
import random

import pytest

from planning.maxflow import FlowNetwork, max_flow_min_cut


def brute_force_min_cut(nodes, edges, s, t):
    """Try every split of the nodes with s on one side and t on the other."""
    others = [n for n in nodes if n not in (s, t)]
    best = float("inf")
    for size in range(len(others) + 1):
        for chosen in itertools.combinations(others, size):
            side = {s, *chosen}
            best = min(best, sum(c for u, v, c in edges if u in side and v not in side))
    return best


def test_textbook_example():
    # CLRS figure 26.1: max flow 23
    edges = [
        ("s", "v1", 16), ("s", "v2", 13), ("v2", "v1", 4), ("v1", "v3", 12),
        ("v3", "v2", 9), ("v2", "v4", 14), ("v4", "v3", 7), ("v3", "t", 20), ("v4", "t", 4),
    ]
    value, cut = max_flow_min_cut(edges, "s", "t")
    assert value == 23
    assert sum(c for _, _, c in cut) == 23


def test_single_path_is_limited_by_its_smallest_edge():
    value, cut = max_flow_min_cut([("a", "b", 9), ("b", "c", 3), ("c", "d", 7)], "a", "d")
    assert value == 3
    assert cut == [("b", "c", 3)]


def test_parallel_paths_add_up():
    edges = [("s", "a", 5), ("a", "t", 5), ("s", "b", 4), ("b", "t", 4)]
    assert max_flow_min_cut(edges, "s", "t")[0] == 9


def test_disconnected_sink_gets_no_flow():
    value, cut = max_flow_min_cut([("s", "a", 5), ("b", "t", 5)], "s", "t")
    assert value == 0 and cut == []


def test_flow_needs_the_reverse_edge():
    # The first BFS path s-a-b-t blocks both s-b-t and s-a-t unless flow can
    # be pushed back along b -> a. Max flow is 2.
    edges = [("s", "a", 1), ("s", "b", 1), ("a", "b", 1), ("a", "t", 1), ("b", "t", 1)]
    assert max_flow_min_cut(edges, "s", "t")[0] == 2


def test_flow_is_conserved_and_within_capacity():
    net = FlowNetwork()
    ids = [net.add_edge(u, v, c) for u, v, c in
           [("s", "a", 10), ("s", "b", 5), ("a", "b", 15), ("a", "t", 4), ("b", "t", 10)]]
    total = net.max_flow("s", "t")
    assert total == 14
    balance = {}
    for e in ids:
        u, v = net.endpoints(e)
        assert 0 <= net.flow_on(e) <= net.capacity_of(e)
        balance[u] = balance.get(u, 0) - net.flow_on(e)
        balance[v] = balance.get(v, 0) + net.flow_on(e)
    assert balance["a"] == 0 and balance["b"] == 0
    assert balance["t"] == total == -balance["s"]


def test_edmonds_karp_uses_shortest_paths_first():
    net = FlowNetwork()
    net.add_edge("s", "t", 1)
    net.add_edge("s", "a", 1)
    net.add_edge("a", "b", 1)
    net.add_edge("b", "t", 1)
    assert net.max_flow("s", "t") == 2
    lengths = [len(path) for path, _ in net.augmenting_paths]
    assert lengths == sorted(lengths) == [2, 4]


def test_cut_edges_are_saturated():
    net = FlowNetwork()
    for u, v, c in [("s", "a", 3), ("s", "b", 2), ("a", "t", 2), ("b", "t", 3), ("a", "b", 1)]:
        net.add_edge(u, v, c)
    value = net.max_flow("s", "t")
    cut = net.min_cut("s")
    assert all(net.flow_on(e) == net.capacity_of(e) for e in cut)
    assert sum(net.capacity_of(e) for e in cut) == value


@pytest.mark.parametrize("seed", range(40))
def test_matches_brute_force_min_cut_on_random_graphs(seed):
    rng = random.Random(seed)
    nodes = list(range(rng.randint(3, 7)))
    edges = [
        (u, v, rng.randint(1, 12))
        for u in nodes for v in nodes
        if u != v and rng.random() < 0.4
    ]
    s, t = 0, nodes[-1]
    value, cut = max_flow_min_cut(edges, s, t)
    assert value == brute_force_min_cut(nodes, edges, s, t)
    assert sum(c for _, _, c in cut) == value


def test_bad_input_is_rejected():
    net = FlowNetwork()
    with pytest.raises(ValueError):
        net.add_edge("a", "b", -1)
    net.add_edge("a", "b", 1)
    with pytest.raises(ValueError):
        net.max_flow("a", "a")
    with pytest.raises(ValueError):
        net.max_flow("a", "zzz")
