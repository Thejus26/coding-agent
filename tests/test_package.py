"""Smoke tests for the coding_agent package."""

import coding_agent


def test_package_has_docstring() -> None:
    assert coding_agent.__doc__ is not None
    assert coding_agent.__doc__.strip() != ""
