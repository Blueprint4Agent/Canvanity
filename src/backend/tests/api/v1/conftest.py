from copy import copy
from unittest.mock import AsyncMock

import pytest

from app import injection


@pytest.fixture
def mock_module(monkeypatch):
    """Exercise real use cases against per-test module contracts without external I/O."""
    local = copy(injection.container())
    # A cached use-case factory can close over concrete modules from an earlier request.
    local._factories = {}
    monkeypatch.setattr(injection, "container", lambda: local)

    def provide(contract):
        module = AsyncMock(spec=contract)
        local._factories[contract] = lambda: module
        return module

    return provide
