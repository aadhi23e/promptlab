from time import perf_counter
from uuid import uuid4

from fastapi import APIRouter

from promptlab_api.schemas.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    UsageMetadata,
)

router = APIRouter()


@router.post(
    "/chat/completions",
    response_model=ChatCompletionResponse,
)
async def create_chat_completion(
    request: ChatCompletionRequest,
) -> ChatCompletionResponse:
    start_time = perf_counter()

    # Temporary mock response.
    # The actual provider integration comes in a later milestone.
    response = ChatCompletionResponse(
        id=f"response-{uuid4().hex}",
        model=request.model or "mock-model",
        content="This is a mock response from PromptLab.",
        finish_reason="stop",
        usage=UsageMetadata(
            prompt_tokens=None,
            completion_tokens=None,
            total_tokens=None,
        ),
        latency_ms=(perf_counter() - start_time) * 1000,
    )

    return response
