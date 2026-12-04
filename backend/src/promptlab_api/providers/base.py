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
    """Common interface implemented by all chat providers."""

    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        """Generate a complete, non-streaming response."""
        ...

    def stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ProviderStreamEvent]:
        """Stream normalized generation events."""
        ...
