from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from promptlab_api.database.engine import get_db_session
from promptlab_api.database.models import ProviderConnectionModel
from promptlab_api.schemas.connection import (
    ConnectionCreate,
    ConnectionResponse,
    ConnectionTestResponse,
    ConnectionUpdate,
)
from promptlab_api.security.credentials import (
    delete_api_key,
    get_api_key,
    save_api_key,
)

router = APIRouter()


def serialize_connection(
    connection: ProviderConnectionModel,
) -> ConnectionResponse:
    return ConnectionResponse(
        id=connection.id,
        name=connection.name,
        adapter=connection.adapter,
        base_url=connection.base_url,
        default_model=connection.default_model,
        timeout_seconds=connection.timeout_seconds,
        max_tokens_parameter=connection.max_tokens_parameter,
        has_api_key=connection.has_api_key,
        created_at=connection.created_at.isoformat(),
        updated_at=connection.updated_at.isoformat(),
    )


async def find_connection(
    session: AsyncSession,
    connection_id: str,
) -> ProviderConnectionModel:
    connection = await session.get(ProviderConnectionModel, connection_id)

    if connection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Provider connection not found.",
        )

    return connection


@router.get("", response_model=list[ConnectionResponse])
async def list_connections(
    session: AsyncSession = Depends(get_db_session),
):
    result = await session.scalars(
        select(ProviderConnectionModel).order_by(ProviderConnectionModel.created_at)
    )

    return [serialize_connection(item) for item in result.all()]


@router.post(
    "",
    response_model=ConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_connection(
    payload: ConnectionCreate,
    session: AsyncSession = Depends(get_db_session),
):
    connection_id = str(uuid4())
    credential_ref = f"provider:{connection_id}"
    api_key = (
        payload.api_key.get_secret_value() if payload.api_key is not None else None
    )

    connection = ProviderConnectionModel(
        id=connection_id,
        name=payload.name.strip(),
        adapter=payload.adapter,
        base_url=str(payload.base_url).rstrip("/"),
        default_model=payload.default_model,
        timeout_seconds=payload.timeout_seconds,
        max_tokens_parameter=payload.max_tokens_parameter,
        credential_ref=credential_ref if api_key else None,
        has_api_key=bool(api_key),
    )

    try:
        if api_key:
            save_api_key(credential_ref, api_key)

        session.add(connection)
        await session.commit()
        await session.refresh(connection)

    except Exception:
        await session.rollback()

        if api_key:
            delete_api_key(credential_ref)

        raise

    return serialize_connection(connection)


@router.get("/{connection_id}", response_model=ConnectionResponse)
async def get_connection(
    connection_id: str,
    session: AsyncSession = Depends(get_db_session),
):
    connection = await find_connection(session, connection_id)
    return serialize_connection(connection)


@router.patch("/{connection_id}", response_model=ConnectionResponse)
async def update_connection(
    connection_id: str,
    payload: ConnectionUpdate,
    session: AsyncSession = Depends(get_db_session),
):
    connection = await find_connection(session, connection_id)
    changes = payload.model_dump(exclude_unset=True)

    new_api_key = changes.pop("api_key", None)

    for field, value in changes.items():
        if value is not None:
            if field == "name":
                value = value.strip()
            elif field == "base_url":
                value = str(value).rstrip("/")

            setattr(connection, field, value)

    if new_api_key is not None:
        credential_ref = f"provider:{connection.id}"
        secret = new_api_key.get_secret_value()

        if secret:
            save_api_key(credential_ref, secret)
            connection.credential_ref = credential_ref
            connection.has_api_key = True
        else:
            delete_api_key(credential_ref)
            connection.credential_ref = None
            connection.has_api_key = False

    await session.commit()
    await session.refresh(connection)

    return serialize_connection(connection)


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_connection(
    connection_id: str,
    session: AsyncSession = Depends(get_db_session),
):
    connection = await find_connection(session, connection_id)
    credential_ref = connection.credential_ref

    await session.delete(connection)
    await session.commit()

    if credential_ref:
        delete_api_key(credential_ref)


@router.post(
    "/{connection_id}/test",
    response_model=ConnectionTestResponse,
)
async def test_connection(
    connection_id: str,
    session: AsyncSession = Depends(get_db_session),
):
    connection = await find_connection(session, connection_id)

    headers = {}
    if connection.credential_ref:
        api_key = get_api_key(connection.credential_ref)

        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

    endpoint = f"{connection.base_url.rstrip('/')}/models"

    try:
        async with httpx.AsyncClient(
            timeout=connection.timeout_seconds,
            follow_redirects=False,
        ) as client:
            response = await client.get(endpoint, headers=headers)
            response.raise_for_status()

        data = response.json()
        models = [
            item["id"]
            for item in data.get("data", [])
            if isinstance(item, dict) and isinstance(item.get("id"), str)
        ]

        return ConnectionTestResponse(
            success=True,
            message="Connection and authentication succeeded.",
            models=models,
        )

    except httpx.TimeoutException:
        return ConnectionTestResponse(
            success=False,
            message="The provider request timed out.",
        )
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            message = "The provider rejected the API key."
        elif exc.response.status_code == 404:
            message = (
                "The models endpoint was not found. "
                "Check that this provider supports the OpenAI-compatible API."
            )
        else:
            message = f"Provider returned HTTP {exc.response.status_code}."

        return ConnectionTestResponse(success=False, message=message)
    except (httpx.RequestError, ValueError):
        return ConnectionTestResponse(
            success=False,
            message="Could not connect or parse the provider response.",
        )
