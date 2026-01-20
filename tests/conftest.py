"""Test configuration for pytest."""

import pytest


def pytest_configure(config):
    """Configure pytest."""
    config.addinivalue_line(
        "markers", "localstack: marks tests as requiring LocalStack"
    )
