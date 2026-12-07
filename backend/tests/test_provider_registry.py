import pytest

from promptlab_api.providers.errors import ProviderNotFoundError
from promptlab_api.providers.registry import ProviderRegistry


class FakeProvider:
    async def complete(self, request):
        raise NotImplementedError


def test_register_and_retrieve_provider() -> None:
    registry = ProviderRegistry(default_connection_id="local")
    provider = FakeProvider()

    registry.register("local", provider)

    assert registry.get("local") is provider
    assert registry.get_default() is provider


def test_unknown_provider_raises_error() -> None:
    registry = ProviderRegistry(default_connection_id="local")

    with pytest.raises(ProviderNotFoundError):
        registry.get("missing")


def test_default_provider_cannot_be_removed() -> None:
    registry = ProviderRegistry(default_connection_id="local")
    registry.register("local", FakeProvider())

    with pytest.raises(ValueError):
        registry.remove("local")


def test_registered_provider_can_be_removed() -> None:
    registry = ProviderRegistry(default_connection_id="local")
    registry.register("local", FakeProvider())
    registry.register("cloud", FakeProvider())

    registry.remove("cloud")

    assert registry.list_connection_ids() == ["local"]
