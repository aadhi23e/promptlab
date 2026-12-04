from typing import Annotated

import httpx
from fastapi import Depends, Request

from promptlab_api.core.config import Settings, get_settings
from promptlab_api.providers.openai_compatible import (
    OpenAICompatibleProvider,
)


def get_http_client(request: Request) -> httpx.AsyncClient:
    """Get the application-scoped HTTPX client."""

    return request.app.state.http_client


def get_chat_provider(
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> OpenAICompatibleProvider:
    """Build the configured chat provider."""

    return OpenAICompatibleProvider(
        settings=settings,
        client=client,
    )
