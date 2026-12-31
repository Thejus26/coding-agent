# Toposort with Cycles

Implement `CycleError` and `toposort(graph: dict[str, list[str]]) -> list[str]` in `solution/toposort.py`.

## Signatures

```python
class CycleError(ValueError):
    """Raised when the dependency graph contains a cycle."""

def toposort(graph: dict[str, list[str]]) -> list[str]: ...
```

## Rules

- `graph` maps each node name to a list of nodes it **depends on** (so every dependency must appear **before** the node that depends on it).
- Nodes mentioned only as dependencies (not as top-level keys) are included in the graph with no dependencies of their own.
- When multiple nodes are available (all their dependencies have been emitted), always choose the **lexicographically smallest** node name first (using a min-heap / priority queue for a stable, deterministic order).
- If the graph contains a cycle, raise `CycleError` with a message that names at least one node in the cycle.
- An empty graph `{}` returns `[]`.
- Do not mutate the input `graph`.
