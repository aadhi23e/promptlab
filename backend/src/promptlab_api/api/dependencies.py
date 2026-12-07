import httpx
from fastapi import HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from promptlab_api.database.models import ProviderConnectionModel
from promptlab_api.providers.connection import ProviderConnection
from promptlab_api.providers.openai_compatible import (
    OpenAICompatibleProvider,
)
from promptlab_api.security.credentials import get_api_key


def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http_client


async def get_chat_provider(
    connection_id: str,
    session: AsyncSession,
    client: httpx.AsyncClient,
) -> OpenAICompatibleProvider:
    connection = await session.get(
        ProviderConnectionModel,
        connection_id,
    )

    if connection is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected provider connection was not found.",
        )

    api_key = None

    if connection.credential_ref:
        secret = get_api_key(connection.credential_ref)

        if secret:
            api_key = secret

    provider_connection = ProviderConnection(
        id=connection.id,
        name=connection.name,
        adapter=connection.adapter,
        base_url=connection.base_url,
        api_key=api_key,
        default_model=connection.default_model,
        timeout_seconds=connection.timeout_seconds,
        max_tokens_parameter=connection.max_tokens_parameter,
    )

    return OpenAICompatibleProvider(
        connection=provider_connection,
        client=client,
    )
