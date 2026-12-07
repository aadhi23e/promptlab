
import json
import logging
import time
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from promptlab_api.api.dependencies import (
    get_chat_provider,
    get_http_client,
)
from promptlab_api.database.engine import get_db_session
from promptlab_api.database.models import (
    ConversationModel,
    MessageModel,
)
from promptlab_api.providers.errors import (
    ProviderAuthenticationError,
    ProviderConnectionError,
    ProviderError,
    ProviderNotFoundError,
    ProviderRateLimitError,
    ProviderTimeoutError,
)
from promptlab_api.schemas.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()


def provider_http_exception(exc: ProviderError) -> HTTPException:
    if isinstance(exc, ProviderNotFoundError):
        code = 404
    elif isinstance(exc, ProviderRateLimitError):
        code = 429
    elif isinstance(exc, ProviderTimeoutError):
        code = 504
    elif isinstance(
        exc,
        (ProviderAuthenticationError, ProviderConnectionError),
    ):
        code = 502
    else:
        code = 502

    return HTTPException(status_code=code, detail=str(exc))


def format_sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


async def get_conversation(
    session: AsyncSession,
    conversation_id: str,
) -> ConversationModel:
    conversation = await session.get(
        ConversationModel,
        conversation_id,
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    return conversation


def update_title_if_new(
    conversation: ConversationModel,
    content: str,
) -> None:
    if conversation.title == "New conversation":
        conversation.title = content.strip()[:60] or "New conversation"


@router.post("/chat/completions", response_model=None)
async def create_chat_completion(
    request: ChatCompletionRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> ChatCompletionResponse | StreamingResponse:

    conversation = await get_conversation(
        session,
        request.conversation_id,
    )

    try:
        provider = await get_chat_provider(
            connection_id=request.connection_id,
            session=session,
            client=client,
        )
    except ProviderError as exc:
        raise provider_http_exception(exc) from exc

    # Only save the latest user message.
    latest_user_message = next(
        (
            message
            for message in reversed(request.messages)
            if message.role == "user"
        ),
        None,
    )

    if latest_user_message is None:
        raise HTTPException(
            status_code=400,
            detail="At least one user message is required.",
        )

    user_message = MessageModel(
        id=str(uuid4()),
        conversation_id=conversation.id,
        role="user",
        content=latest_user_message.content,
        connection_id=request.connection_id,
        model=request.model or conversation.model,
    )

    conversation.connection_id = request.connection_id
    conversation.model = request.model or conversation.model
    update_title_if_new(conversation, latest_user_message.content)

    session.add(user_message)

    # Commit the user message before calling the provider.
    await session.commit()

    logger.info(
        "Chat generation started: conversation=%s provider=%s model=%s",
        conversation.id,
        request.connection_id,
        request.model,
    )

    if not request.stream:
        started = time.perf_counter()

        try:
            response = await provider.complete(request)

            duration_ms = (time.perf_counter() - started) * 1000

            assistant_message = MessageModel(
                id=str(uuid4()),
                conversation_id=conversation.id,
                role="assistant",
                content=response.content,
                connection_id=request.connection_id,
                model=response.model,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                top_p=request.top_p,
                top_k=request.top_k,
                reasoning_effort=request.reasoning_effort,
                prompt_tokens=(
                    response.usage.prompt_tokens if response.usage else None
                ),
                completion_tokens=(
                    response.usage.completion_tokens if response.usage else None
                ),
                total_tokens=(
                    response.usage.total_tokens if response.usage else None
                ),
                latency_ms=response.latency_ms,
                generation_duration_ms=duration_ms,
                finish_reason=response.finish_reason,
            )

            if assistant_message.completion_tokens and duration_ms > 0:
                assistant_message.tokens_per_second = (
                    assistant_message.completion_tokens
                    / (duration_ms / 1000)
                )

            session.add(assistant_message)
            conversation.updated_at = user_message.created_at

            await session.commit()

            return response

        except ProviderError as exc:
            await session.rollback()
            logger.warning("Provider generation failed: %s", exc)
            raise provider_http_exception(exc) from exc

    async def generate_events() -> AsyncIterator[str]:
        started = time.perf_counter()
        first_token_at: float | None = None

        content_parts: list[str] = []
        usage: dict = {}
        finish_reason = None
        generation_error = None

        try:
            async for event in provider.stream(request):
                data = event.model_dump(exclude_none=True)

                # Normalize the content delta.
                delta = data.get("delta", "")

                if isinstance(delta, str) and delta:
                    if first_token_at is None:
                        first_token_at = time.perf_counter()

                    content_parts.append(delta)

                if data.get("usage"):
                    usage.update(data["usage"])

                if data.get("finish_reason"):
                    finish_reason = data["finish_reason"]

                yield format_sse({
                    "type": "delta",
                    **data,
                })

            finish_reason = finish_reason or "stop"

            yield format_sse({"type": "done"})
            yield "data: [DONE]\n\n"

        except ProviderError as exc:
            generation_error = str(exc)
            logger.warning(
                "Provider streaming error: %s",
                exc,
            )

            yield format_sse({
                "type": "error",
                "error": generation_error,
            })

        except Exception:
            generation_error = "Unexpected generation error."
            logger.exception("Unexpected chat streaming error")

            yield format_sse({
                "type": "error",
                "error": generation_error,
            })

        finally:
            ended = time.perf_counter()

            duration_ms = (ended - started) * 1000

            first_token_ms = (
                (first_token_at - started) * 1000
                if first_token_at is not None
                else None
            )

            assistant_content = "".join(content_parts)

            completion_tokens = usage.get("completion_tokens")
            prompt_tokens = usage.get("prompt_tokens")
            total_tokens = usage.get("total_tokens")

            tokens_per_second = None

            if completion_tokens is not None and first_token_at is not None:
                generation_seconds = ended - first_token_at

                if generation_seconds > 0:
                    tokens_per_second = (
                        completion_tokens / generation_seconds
                    )

            if assistant_content:
                try:
                    assistant_message = MessageModel(
                        id=str(uuid4()),
                        conversation_id=conversation.id,
                        role="assistant",
                        content=assistant_content,
                        connection_id=request.connection_id,
                        model=request.model or conversation.model,
                        temperature=request.temperature,
                        max_tokens=request.max_tokens,
                        top_p=request.top_p,
                        top_k=request.top_k,
                        reasoning_effort=request.reasoning_effort,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                        latency_ms=duration_ms,
                        time_to_first_token_ms=first_token_ms,
                        generation_duration_ms=duration_ms,
                        tokens_per_second=tokens_per_second,
                        finish_reason=(
                            "error" if generation_error else finish_reason
                        ),
                    )

                    session.add(assistant_message)

                    conversation.updated_at = assistant_message.created_at

                    await session.commit()

                    logger.info(
                        "Assistant message saved: conversation=%s "
                        "duration=%.2fms tokens_per_second=%s",
                        conversation.id,
                        duration_ms,
                        tokens_per_second,
                    )

                except Exception:
                    await session.rollback()
                    logger.exception("Could not save assistant message")

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )
