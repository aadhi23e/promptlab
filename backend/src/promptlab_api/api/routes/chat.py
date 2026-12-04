import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from promptlab_api.api.dependencies import get_chat_provider
from promptlab_api.providers.errors import (
    ProviderAuthenticationError,
    ProviderConnectionError,
    ProviderError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from promptlab_api.providers.openai_compatible import (
    OpenAICompatibleProvider,
)
from promptlab_api.schemas.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
)

router = APIRouter()


def provider_http_exception(exc: ProviderError) -> HTTPException:
    """Translate provider errors into HTTP errors."""

    if isinstance(exc, ProviderRateLimitError):
        status_code = 429
    elif isinstance(exc, ProviderTimeoutError):
        status_code = 504
    elif isinstance(exc, ProviderAuthenticationError):
        status_code = 502
    elif isinstance(exc, ProviderConnectionError):
        status_code = 502
    else:
        status_code = 502

    return HTTPException(
        status_code=status_code,
        detail=str(exc),
    )


def format_sse(data: dict) -> str:
    """Serialize an SSE data event."""

    return f"data: {json.dumps(data)}\n\n"


@router.post(
    "/chat/completions",
    response_model=None,
)
async def create_chat_completion(
    request: ChatCompletionRequest,
    provider: Annotated[
        OpenAICompatibleProvider,
        Depends(get_chat_provider),
    ],
) -> ChatCompletionResponse | StreamingResponse:
    """Generate a normal or streamed chat completion."""

    if not request.stream:
        try:
            return await provider.complete(request)
        except ProviderError as exc:
            raise provider_http_exception(exc) from exc

    async def generate_events() -> AsyncIterator[str]:
        try:
            async for event in provider.stream(request):
                yield format_sse(
                    {
                        "type": "delta",
                        **event.model_dump(exclude_none=True),
                    }
                )

            yield format_sse({"type": "done"})
            yield "data: [DONE]\n\n"

        except ProviderError as exc:
            # HTTP headers have already been sent for a stream.
            # Report the failure as an SSE event instead.
            yield (f"event: error\ndata: {json.dumps({'error': str(exc)})}\n\n")

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
