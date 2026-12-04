from collections.abc import AsyncIterator
from time import perf_counter
from uuid import uuid4

from promptlab_api.providers.base import (
    ChatProvider,
    ProviderStreamEvent,
)
from promptlab_api.schemas.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    UsageMetadata,
)


class MockChatProvider:
    """Mock provider for development and testing."""

    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        start_time = perf_counter()

        return ChatCompletionResponse(
            id=f"response-{uuid4().hex}",
            model=request.model or "mock-model",
            content="This is a mock response from PromptLab.",
            finish_reason="stop",
            usage=UsageMetadata(),
            latency_ms=(perf_counter() - start_time) * 1000,
        )

    async def stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ProviderStreamEvent]:
        content = "This is a mock streamed response."

        for word in content.split(" "):
            yield ProviderStreamEvent(delta=f"{word} ")

        yield ProviderStreamEvent(
            delta="",
            finish_reason="stop",
        )
