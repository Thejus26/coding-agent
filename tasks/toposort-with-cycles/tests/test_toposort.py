import copy

import pytest
from toposort import CycleError, toposort


def test_empty_graph() -> None:
    assert toposort({}) == []


def test_simple_dependency_order() -> None:
    graph = {"app": ["lib"], "lib": ["core"]}
    assert toposort(graph) == ["core", "lib", "app"]


def test_stable_lexicographical_order() -> None:
    graph = {"b": [], "a": [], "c": ["a"]}
    assert toposort(graph) == ["a", "b", "c"]


def test_diamond_graph() -> None:
    graph = {"d": ["b", "c"], "b": ["a"], "c": ["a"], "a": []}
    assert toposort(graph) == ["a", "b", "c", "d"]


def test_self_cycle_raises_and_names_node() -> None:
    with pytest.raises(CycleError, match="q9"):
        toposort({"q9": ["q9"]})


def test_multi_node_cycle_raises_and_names_node() -> None:
    with pytest.raises(CycleError, match="n7|n8|n9"):
        toposort({"n7": ["n8"], "n8": ["n9"], "n9": ["n7"]})


def test_newly_freed_node_goes_before_larger_ready_node() -> None:
    graph = {"b": [], "c": [], "a": ["b"]}
    assert toposort(graph) == ["b", "a", "c"]


def test_input_is_not_mutated() -> None:
    graph = {"d": ["c", "b"], "c": ["a"], "b": ["a"]}
    original = copy.deepcopy(graph)
    toposort(graph)
    assert graph == original
