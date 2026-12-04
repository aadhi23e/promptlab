import httpx
import pytest
import json

from promptlab_api.core.config import Settings
from promptlab_api.providers.errors import (
    ProviderAuthenticationError,
    ProviderResponseError,
)
from promptlab_api.providers.openai_compatible import (
    OpenAICompatibleProvider,
)
from promptlab_api.schemas.chat import ChatCompletionRequest


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        provider_base_url="https://example.com/v1",
        provider_api_key="test-secret",
        provider_model="test-model",
        provider_timeout_seconds=30,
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
    settings: Settings,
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
        provider = OpenAICompatibleProvider(settings, client)

        events = [event async for event in provider.stream(request_data)]

    content = "".join(event.delta for event in events)

    assert content == "Hello there!"
    assert events[-1].finish_reason == "stop"


@pytest.mark.asyncio
async def test_streaming_authentication_error(
    settings: Settings,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(settings, client)

        with pytest.raises(ProviderAuthenticationError):
            _ = [event async for event in provider.stream(request_data)]


@pytest.mark.asyncio
async def test_invalid_stream_event(
    settings: Settings,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            text="data: {invalid-json}\n\n",
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(settings, client)

        with pytest.raises(ProviderResponseError):
            _ = [event async for event in provider.stream(request_data)]
