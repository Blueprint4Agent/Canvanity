from typing import get_type_hints
from unittest.mock import AsyncMock

import pytest

from app.injection import container


@pytest.fixture
def mock_module(monkeypatch):
    """Inject a per-test module into real community use cases, leaving authentication intact."""
    modules = {}
    resolver = container()
    original = resolver.resolve

    def resolve(operation):
        contract = get_type_hints(operation.__init__).get("module")
        if contract in modules:
            return operation(module=modules[contract])
        return original(operation)

    monkeypatch.setattr(resolver, "resolve", resolve)

    def provide(contract):
        modules[contract] = AsyncMock(spec=contract)
        return modules[contract]

    return provide
