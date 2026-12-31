"""Reference solution for toposort-with-cycles."""

import heapq


class CycleError(ValueError):
    """Raised when a directed graph contains a cycle."""


def toposort(graph: dict[str, list[str]]) -> list[str]:
    """Return nodes in lexicographically smallest topological order."""
    if not graph:
        return []

    nodes: set[str] = set(graph.keys())
    for deps in graph.values():
        nodes.update(deps)

    in_degree: dict[str, int] = {node: 0 for node in nodes}
    dependents: dict[str, list[str]] = {node: [] for node in nodes}
    for node, deps in graph.items():
        for dep in deps:
            dependents[dep].append(node)
            in_degree[node] += 1

    ready = [node for node, deg in in_degree.items() if deg == 0]
    heapq.heapify(ready)

    order: list[str] = []
    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for nxt in dependents[node]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                heapq.heappush(ready, nxt)

    if len(order) != len(nodes):
        remaining = sorted(nodes - set(order))
        raise CycleError(f"Cycle detected involving: {', '.join(remaining)}")
    return order
