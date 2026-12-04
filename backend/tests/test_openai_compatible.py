import httpx
import pytest

from promptlab_api.core.config import Settings
from promptlab_api.providers.errors import (
    ProviderAuthenticationError,
    ProviderTimeoutError,
)
from promptlab_api.providers.openai_compatible import (
    OpenAICompatibleProvider,
)
from promptlab_api.schemas.chat import ChatCompletionRequest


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


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        provider_base_url="https://example.com/v1",
        provider_api_key="test-secret",
        provider_model="test-model",
        provider_timeout_seconds=30,
    )


@pytest.mark.asyncio
async def test_successful_completion(
    settings: Settings,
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

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        provider = OpenAICompatibleProvider(settings, client)

        result = await provider.complete(request_data)

    assert result.id == "chatcmpl-test"
    assert result.content == "Async programming explained."
    assert result.model == "test-model"
    assert result.usage is not None
    assert result.usage.total_tokens == 30


@pytest.mark.asyncio
async def test_authentication_error(
    settings: Settings,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        provider = OpenAICompatibleProvider(settings, client)

        with pytest.raises(ProviderAuthenticationError):
            await provider.complete(request_data)


@pytest.mark.asyncio
async def test_timeout_error(
    settings: Settings,
    request_data: ChatCompletionRequest,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated timeout")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:
        provider = OpenAICompatibleProvider(settings, client)

        with pytest.raises(ProviderTimeoutError):
            await provider.complete(request_data)


@pytest.mark.asyncio
async def test_missing_model_is_rejected(
    settings: Settings,
) -> None:
    settings_without_model = Settings(
        _env_file=None,
        provider_base_url="https://example.com/v1",
        provider_api_key="test-secret",
        provider_model=None,
    )

    request = ChatCompletionRequest(
        messages=[
            {"role": "user", "content": "Hello"}
        ]
    )

    async with httpx.AsyncClient() as client:
        provider = OpenAICompatibleProvider(
            settings_without_model,
            client,
        )

        from promptlab_api.providers.errors import ProviderError

        with pytest.raises(ProviderError, match="No model configured"):
            await provider.complete(request)