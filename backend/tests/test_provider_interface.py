import pytest

from promptlab_api.providers.base import ChatProvider
from promptlab_api.providers.mock import MockChatProvider
from promptlab_api.schemas.chat import ChatCompletionRequest


@pytest.fixture
def provider() -> ChatProvider:
    return MockChatProvider()


@pytest.fixture
def request_data() -> ChatCompletionRequest:
    return ChatCompletionRequest(
        messages=[
            {
                "role": "user",
                "content": "Explain Python async.",
            }
        ]
    )


@pytest.mark.asyncio
async def test_mock_provider_completion(
    provider: ChatProvider,
    request_data: ChatCompletionRequest,
) -> None:
    response = await provider.complete(request_data)

    assert response.model == "mock-model"
    assert response.content == "This is a mock response from PromptLab."
    assert response.finish_reason == "stop"


@pytest.mark.asyncio
async def test_mock_provider_stream(
    provider: ChatProvider,
    request_data: ChatCompletionRequest,
) -> None:
    events = [event async for event in provider.stream(request_data)]

    content = "".join(event.delta for event in events)

    assert content == "This is a mock streamed response. "
    assert events[-1].finish_reason == "stop"
