import json
import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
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
    ChatMessage,
)
from promptlab_api.schemas.conversations import (
    ConversationMessageCreate,
    MessageResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()


def format_sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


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


async def get_existing_conversation(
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


@router.get(
    "/{conversation_id}/messages",
    response_model=list[MessageResponse],
)
async def list_messages(
    conversation_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    await get_existing_conversation(session, conversation_id)

    result = await session.scalars(
        select(MessageModel)
        .where(MessageModel.conversation_id == conversation_id)
        .order_by(MessageModel.created_at, MessageModel.id)
    )

    return list(result.all())


@router.post(
    "/{conversation_id}/messages",
    response_model=None,
)
async def create_message(
    conversation_id: str,
    payload: ConversationMessageCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
):
    conversation = await get_existing_conversation(
        session,
        conversation_id,
    )

    try:
        provider = await get_chat_provider(
            connection_id=payload.connection_id,
            session=session,
            client=client,
        )
    except ProviderError as exc:
        raise provider_http_exception(exc) from exc

    # Save the user's message before starting generation.
    user_message = MessageModel(
        id=str(uuid4()),
        conversation_id=conversation.id,
        role="user",
        content=payload.content,
        connection_id=payload.connection_id,
        model=payload.model,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        top_p=payload.top_p,
        top_k=payload.top_k,
        reasoning_effort=payload.reasoning_effort,
    )

    conversation.connection_id = payload.connection_id
    conversation.model = payload.model or conversation.model

    if conversation.title == "New conversation":
        conversation.title = payload.content.strip()[:60]

    session.add(user_message)
    await session.commit()

    # Retrieve persisted history, including the new user message.
    result = await session.scalars(
        select(MessageModel)
        .where(MessageModel.conversation_id == conversation.id)
        .order_by(MessageModel.created_at, MessageModel.id)
    )

    history = list(result.all())

    # Keep the latest 100 messages for this initial implementation.
    history = history[-100:]

    chat_messages = [
        ChatMessage(role=message.role, content=message.content)
        for message in history
    ]

    chat_request = ChatCompletionRequest(
        connection_id=payload.connection_id,
        model=payload.model,
        messages=chat_messages,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        top_p=payload.top_p,
        top_k=payload.top_k,
        reasoning_effort=payload.reasoning_effort,
        stream=payload.stream,
    )

    if not payload.stream:
        started = time.perf_counter()

        try:
            response = await provider.complete(chat_request)

            duration_ms = (time.perf_counter() - started) * 1000

            assistant_message = MessageModel(
                id=str(uuid4()),
                conversation_id=conversation.id,
                role="assistant",
                content=response.content,
                connection_id=payload.connection_id,
                model=response.model,
                temperature=payload.temperature,
                max_tokens=payload.max_tokens,
                top_p=payload.top_p,
                top_k=payload.top_k,
                reasoning_effort=payload.reasoning_effort,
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
            conversation.updated_at = datetime.now(timezone.utc)

            await session.commit()

            return response

        except ProviderError as exc:
            await session.rollback()
            raise provider_http_exception(exc) from exc

    async def generate_events() -> AsyncIterator[str]:
        started = time.perf_counter()
        first_token_at: float | None = None

        content_parts: list[str] = []
        usage = None
        finish_reason = None
        generation_error = False

        try:
            async for event in provider.stream(chat_request):
                if event.delta:
                    if first_token_at is None:
                        first_token_at = time.perf_counter()

                    content_parts.append(event.delta)

                if event.usage is not None:
                    usage = event.usage

                if event.finish_reason:
                    finish_reason = event.finish_reason

                yield format_sse({
                    "type": "delta",
                    **event.model_dump(exclude_none=True),
                })

            yield format_sse({"type": "done"})
            yield "data: [DONE]\n\n"

        except ProviderError as exc:
            generation_error = True
            logger.warning("Provider streaming error: %s", exc)

            yield format_sse({
                "type": "error",
                "error": str(exc),
            })

        except Exception:
            generation_error = True
            logger.exception("Unexpected message generation error")

            yield format_sse({
                "type": "error",
                "error": "Unexpected generation error.",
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

            if assistant_content:
                try:
                    completion_tokens = (
                        usage.completion_tokens if usage else None
                    )

                    generation_seconds = (
                        ended - first_token_at
                        if first_token_at is not None
                        else 0
                    )

                    tokens_per_second = None

                    if completion_tokens is not None and generation_seconds > 0:
                        tokens_per_second = (
                            completion_tokens / generation_seconds
                        )

                    assistant_message = MessageModel(
                        id=str(uuid4()),
                        conversation_id=conversation.id,
                        role="assistant",
                        content=assistant_content,
                        connection_id=payload.connection_id,
                        model=payload.model or conversation.model,
                        temperature=payload.temperature,
                        max_tokens=payload.max_tokens,
                        top_p=payload.top_p,
                        top_k=payload.top_k,
                        reasoning_effort=payload.reasoning_effort,
                        prompt_tokens=(
                            usage.prompt_tokens if usage else None
                        ),
                        completion_tokens=completion_tokens,
                        total_tokens=(
                            usage.total_tokens if usage else None
                        ),
                        latency_ms=duration_ms,
                        time_to_first_token_ms=first_token_ms,
                        generation_duration_ms=duration_ms,
                        tokens_per_second=tokens_per_second,
                        finish_reason=(
                            "error" if generation_error else finish_reason
                        ),
                    )

                    session.add(assistant_message)
                    conversation.updated_at = datetime.now(timezone.utc)

                    await session.commit()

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