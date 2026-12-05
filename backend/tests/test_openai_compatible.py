import httpx
import pytest

from promptlab_api.providers.connection import ProviderConnection
from promptlab_api.providers.errors import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderTimeoutError,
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
                "content": "Explain Python async.",
            }
        ],
        model="test-model",
    )


@pytest.mark.asyncio
async def test_successful_completion(
    connection: ProviderConnection,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-secret"

        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "model": "test-model",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Async programming explained.",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 10,
                    "completion_tokens": 20,
                    "total_tokens": 30,
                },
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(connection, client)

        result = await provider.complete(request_data)

    assert result.id == "chatcmpl-test"
    assert result.content == "Async programming explained."
    assert result.model == "test-model"
    assert result.usage is not None
    assert result.usage.total_tokens == 30


@pytest.mark.asyncio
async def test_authentication_error(
    connection: ProviderConnection,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(connection, client)

        with pytest.raises(ProviderAuthenticationError):
            await provider.complete(request_data)


@pytest.mark.asyncio
async def test_timeout_error(
    connection: ProviderConnection,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated timeout")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleProvider(connection, client)

        with pytest.raises(ProviderTimeoutError):
            await provider.complete(request_data)


@pytest.mark.asyncio
async def test_missing_model_is_rejected(
    connection: ProviderConnection,
) -> None:
    connection_without_model = connection.model_copy(update={"default_model": None})

    request = ChatCompletionRequest(
        messages=[
            {
                "role": "user",
                "content": "Hello",
            }
        ]
    )

    async with httpx.AsyncClient() as client:
        provider = OpenAICompatibleProvider(
            connection_without_model,
            client,
        )

        with pytest.raises(
            ProviderError,
            match="No model configured",
        ):
            await provider.complete(request)


def test_provider_payload_includes_reasoning_effort(
    connection: ProviderConnection,
) -> None:
    request = ChatCompletionRequest(
        model="test-model",
        messages=[{"role": "user", "content": "Explain APIs."}],
        max_tokens=500,
        reasoning_effort="minimal",
    )

    provider = OpenAICompatibleProvider(
        connection,
        httpx.AsyncClient(),
    )

    payload = provider._get_payload(
        request,
        "test-model",
        stream=False,
    )

    assert payload["reasoning_effort"] == "minimal"
    assert payload["max_tokens"] == 500


def test_provider_payload_omits_reasoning_effort_by_default(
    connection: ProviderConnection,
) -> None:
    request = ChatCompletionRequest(
        model="test-model",
        messages=[{"role": "user", "content": "Hello"}],
    )

    provider = OpenAICompatibleProvider(
        connection,
        httpx.AsyncClient(),
    )

    payload = provider._get_payload(
        request,
        "test-model",
        stream=False,
    )

    assert "reasoning_effort" not in payload
