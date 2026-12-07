
from datetime import datetime
from uuid import uuid4
from typing import Annotated
from sqlalchemy.orm import selectinload
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from promptlab_api.database.engine import get_db_session
from promptlab_api.database.models import (
    ConversationModel,
    MessageModel,
)

router = APIRouter()


class ConversationCreate(BaseModel):
    title: str = Field(default="New conversation", min_length=1, max_length=200)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    model: str | None
    connection_id: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    latency_ms: float | None
    time_to_first_token_ms: float | None
    generation_duration_ms: float | None
    tokens_per_second: float | None
    estimated_cost: float | None
    finish_reason: str | None
    temperature: float | None
    max_tokens: int | None
    top_p: float | None
    top_k: int | None
    reasoning_effort: str | None
    created_at: datetime


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    connection_id: str | None
    model: str | None
    created_at: datetime
    updated_at: datetime


class ConversationDetail(ConversationResponse):
    messages: list[MessageResponse]


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    result = await session.scalars(
        select(ConversationModel).order_by(
            ConversationModel.updated_at.desc()
        )
    )

    return list(result.all())


@router.post(
    "",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    payload: ConversationCreate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    conversation = ConversationModel(
        id=str(uuid4()),
        title=payload.title.strip(),
    )

    session.add(conversation)
    await session.commit()
    await session.refresh(conversation)

    return conversation


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    result = await session.execute(
        select(ConversationModel)
        .options(selectinload(ConversationModel.messages))
        .where(ConversationModel.id == conversation_id)
    )

    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    return conversation


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    conversation = await session.get(ConversationModel, conversation_id)

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    conversation.title = payload.title.strip()
    await session.commit()
    await session.refresh(conversation)

    return conversation


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_conversation(
    conversation_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
):
    conversation = await session.get(ConversationModel, conversation_id)

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    await session.delete(conversation)
    await session.commit()
