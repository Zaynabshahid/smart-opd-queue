"""Maximum flow with the Edmonds Karp algorithm, written from scratch.

The network is stored as a residual graph. Every edge u -> v with capacity c
is kept together with a reverse edge v -> u of capacity 0, at neighbouring
positions in the edge arrays (edge i and edge i ^ 1 are each other's
reverse). Pushing f units along an edge adds f to its flow and subtracts f
from the flow of its reverse, so the residual capacity of any edge is
capacity - flow.

Edmonds Karp is Ford Fulkerson with one rule: always augment along a
shortest path (fewest edges) in the residual graph, found by breadth first
search. With that rule the number of augmentations is at most V * E / 2, and
each BFS costs O(E), so the whole algorithm runs in O(V * E^2) whatever the
capacities are.

When no augmenting path is left, the nodes still reachable from the source
in the residual graph form the source side S of a minimum cut. Every
original edge leaving S is saturated, and their capacities add up to exactly
the maximum flow (max flow min cut theorem).
"""

from typing import Dict, Hashable, List, Optional, Set, Tuple


class FlowNetwork:
    """A directed graph with integer or real edge capacities."""

    def __init__(self) -> None:
        self._index: Dict[Hashable, int] = {}  # node label -> number
        self._labels: List[Hashable] = []
        self._adjacent: List[List[int]] = []  # node -> ids of edges leaving it
        self._to: List[int] = []
        self._capacity: List[float] = []
        self._flow: List[float] = []
        self.augmenting_paths: List[Tuple[List[Hashable], float]] = []

    # ----- building ---------------------------------------------------------

    def add_node(self, label: Hashable) -> int:
        if label not in self._index:
            self._index[label] = len(self._labels)
            self._labels.append(label)
            self._adjacent.append([])
        return self._index[label]

    def add_edge(self, u: Hashable, v: Hashable, capacity: float) -> int:
        """Add the edge u -> v and return its id. Parallel edges are allowed."""
        if capacity < 0:
            raise ValueError("capacity of %r -> %r must not be negative" % (u, v))
        a, b = self.add_node(u), self.add_node(v)
        edge = len(self._to)
        # forward edge, then its reverse at edge + 1 (so edge ^ 1 finds the pair)
        self._to += [b, a]
        self._capacity += [capacity, 0]
        self._flow += [0, 0]
        self._adjacent[a].append(edge)
        self._adjacent[b].append(edge + 1)
        return edge

    @property
    def node_count(self) -> int:
        return len(self._labels)

    @property
    def edge_count(self) -> int:
        return len(self._to) // 2

    def residual(self, edge: int) -> float:
        return self._capacity[edge] - self._flow[edge]

    def flow_on(self, edge: int) -> float:
        return self._flow[edge]

    def capacity_of(self, edge: int) -> float:
        return self._capacity[edge]

    def endpoints(self, edge: int) -> Tuple[Hashable, Hashable]:
        return self._labels[self._to[edge ^ 1]], self._labels[self._to[edge]]

    # ----- the algorithm ----------------------------------------------------

    def _shortest_augmenting_path(self, s: int, t: int) -> Optional[List[int]]:
        """BFS over edges with spare capacity. Returns the edge ids of a
        shortest s -> t path, or None when t cannot be reached."""
        parent_edge = [-1] * self.node_count
        seen = [False] * self.node_count
        seen[s] = True
        queue = [s]
        head = 0  # a list plus a head pointer is a FIFO queue
        while head < len(queue):
            u = queue[head]
            head += 1
            for edge in self._adjacent[u]:
                v = self._to[edge]
                if not seen[v] and self.residual(edge) > 0:
                    seen[v] = True
                    parent_edge[v] = edge
                    if v == t:
                        path = []
                        while v != s:
                            path.append(parent_edge[v])
                            v = self._to[parent_edge[v] ^ 1]
                        path.reverse()
                        return path
                    queue.append(v)
        return None

    def max_flow(self, source: Hashable, sink: Hashable) -> float:
        """Run Edmonds Karp from source to sink and return the flow value.
        The flow on every edge is kept, so min_cut and flow_on can be asked
        afterwards."""
        if source not in self._index or sink not in self._index:
            raise ValueError("source and sink must be nodes of the network")
        s, t = self._index[source], self._index[sink]
        if s == t:
            raise ValueError("source and sink must be different nodes")
        total = 0
        self.augmenting_paths = []
        while True:
            path = self._shortest_augmenting_path(s, t)
            if path is None:
                return total
            push = min(self.residual(edge) for edge in path)
            for edge in path:
                self._flow[edge] += push
                self._flow[edge ^ 1] -= push
            total += push
            nodes = [self._labels[s]] + [self._labels[self._to[edge]] for edge in path]
            self.augmenting_paths.append((nodes, push))

    def source_side(self, source: Hashable) -> Set[Hashable]:
        """Nodes reachable from source along edges with spare capacity.
        After max_flow this is the source side of a minimum cut."""
        s = self._index[source]
        seen = [False] * self.node_count
        seen[s] = True
        stack = [s]
        while stack:
            u = stack.pop()
            for edge in self._adjacent[u]:
                v = self._to[edge]
                if not seen[v] and self.residual(edge) > 0:
                    seen[v] = True
                    stack.append(v)
        return {self._labels[i] for i in range(self.node_count) if seen[i]}

    def min_cut(self, source: Hashable) -> List[int]:
        """Ids of the original edges going from the source side to the rest.
        Call after max_flow. Their capacities add up to the max flow."""
        side = self.source_side(source)
        cut = []
        for edge in range(0, len(self._to), 2):  # forward edges only
            u, v = self.endpoints(edge)
            if u in side and v not in side and self._capacity[edge] > 0:
                cut.append(edge)
        return cut


def max_flow_min_cut(
    edges: List[Tuple[Hashable, Hashable, float]], source: Hashable, sink: Hashable
) -> Tuple[float, List[Tuple[Hashable, Hashable, float]]]:
    """Convenience wrapper: (u, v, capacity) triples in, (flow value, cut
    edges as (u, v, capacity)) out."""
    network = FlowNetwork()
    for u, v, capacity in edges:
        network.add_edge(u, v, capacity)
    network.add_node(source)
    network.add_node(sink)
    value = network.max_flow(source, sink)
    cut = [network.endpoints(e) + (network.capacity_of(e),) for e in network.min_cut(source)]
    return value, cut
