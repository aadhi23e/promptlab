import json

import httpx
import pytest

from promptlab_api.providers.connection import ProviderConnection
from promptlab_api.providers.errors import (
    ProviderAuthenticationError,
    ProviderResponseError,
)
from promptlab_api.providers.openai_compatible import (
    OpenAICompatibleProvider,
)
from promptlab_api.schemas.chat import ChatCompletionRequest


@pytest.fixture
def connection() -> ProviderConnection:
    return ProviderConnection(
        id="test-provider",
        name="Test provider",
        base_url="https://example.com/v1",
        api_key="test-secret",
        default_model="test-model",
        timeout_seconds=30,
        max_tokens_parameter="max_tokens",
    )


@pytest.fixture
def request_data() -> ChatCompletionRequest:
    return ChatCompletionRequest(
        messages=[
            {
                "role": "user",
                "content": "Say hello.",
            }
        ],
        model="test-model",
    )


@pytest.mark.asyncio
async def test_streaming_response(
    connection: ProviderConnection,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-secret"

        payload = json.loads(request.content)
        assert payload["stream"] is True

        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text=(
                'data: {"choices":[{"delta":{"content":"Hello"},"finish_reason":null}]}\n\n'
                'data: {"choices":[{"delta":{"content":" there!"},"finish_reason":null}]}\n\n'
                'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
                "data: [DONE]\n\n"
            ),
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(connection, client)

        events = [event async for event in provider.stream(request_data)]

    content = "".join(event.delta for event in events)

    assert content == "Hello there!"
    assert events[-1].finish_reason == "stop"


@pytest.mark.asyncio
async def test_streaming_authentication_error(
    connection: ProviderConnection,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(connection, client)

        with pytest.raises(ProviderAuthenticationError):
            _ = [event async for event in provider.stream(request_data)]


@pytest.mark.asyncio
async def test_invalid_stream_event(
    connection: ProviderConnection,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            text="data: {invalid-json}\n\n",
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(connection, client)

        with pytest.raises(ProviderResponseError):
            _ = [event async for event in provider.stream(request_data)]
