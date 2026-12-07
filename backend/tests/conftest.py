import httpx
import pytest

from promptlab_api.providers.connection import ProviderConnection


@pytest.fixture
def provider_connection() -> ProviderConnection:
    return ProviderConnection(
        id="test-provider",
        name="Test provider",
        base_url="https://example.com/v1",
        api_key="test-key",
        default_model="test-model",
        timeout_seconds=30,
        max_tokens_parameter="max_tokens",
    )


@pytest.fixture
def http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json={}))
    )
