from collections.abc import AsyncIterator
from typing import Protocol

from pydantic import BaseModel

from promptlab_api.schemas.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    UsageMetadata,
)


class ProviderStreamEvent(BaseModel):
    """A normalized event emitted during streamed generation."""

    delta: str = ""
    finish_reason: str | None = None
    usage: UsageMetadata | None = None


class ChatProvider(Protocol):
    """Common interface for non-streaming chat providers."""

    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        ...


class StreamingChatProvider(ChatProvider, Protocol):
    """Additional interface for providers supporting streaming."""

    def stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ProviderStreamEvent]:
        ...