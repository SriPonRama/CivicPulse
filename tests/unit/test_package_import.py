"""Minimal smoke tests verifying CivicPulse package structure and imports."""

import importlib

import pytest


import utils.transport
import utils.session
@pytest.mark.parametrize(
    "module_name",
    [
        "civicpulse",
        "civicpulse.ingestion",
        "civicpulse.validation",
        "civicpulse.transformation",
        "civicpulse.analytics",
        "civicpulse.dashboard",
    ],
)
def test_package_imports(module_name: str) -> None:
    """Verify the root package and all planned subpackages can be imported."""
    module = importlib.import_module(module_name)
    assert module is not None
