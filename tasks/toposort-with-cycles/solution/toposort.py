"""Deterministic topological sort with cycle detection."""


class CycleError(ValueError):
    """Raised when a directed graph contains a cycle."""


def toposort(graph: dict[str, list[str]]) -> list[str]:
    """Return nodes in lexicographically smallest topological order."""
    raise NotImplementedError
