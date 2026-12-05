from typing import Annotated

import httpx
from fastapi import Depends, Request

from promptlab_api.core.config import Settings, get_settings
from promptlab_api.providers.base import ChatProvider
from promptlab_api.providers.connection import ProviderConnection
from promptlab_api.providers.openai_compatible import (
    OpenAICompatibleProvider,
)
from promptlab_api.providers.registry import ProviderRegistry


def get_http_client(request: Request) -> httpx.AsyncClient:
    """Get the application-scoped HTTPX client."""

    return request.app.state.http_client


def get_provider_registry(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> ProviderRegistry:
    """Get the application-scoped provider registry."""

    registry = getattr(request.app.state, "provider_registry", None)

    if registry is not None:
        return registry

    # Temporary bootstrap connection.
    # The connection manager will replace this in a future milestone.
    connection = ProviderConnection(
        id="default",
        name="Default provider",
        adapter="openai-compatible",
        base_url=settings.provider_base_url,
        api_key=settings.provider_api_key,
        default_model=settings.provider_model,
        timeout_seconds=settings.provider_timeout_seconds,
        max_tokens_parameter=settings.provider_max_tokens_parameter,
    )

    registry = ProviderRegistry(default_connection_id="default")

    provider = OpenAICompatibleProvider(
        connection=connection,
        client=client,
    )

    registry.register(connection.id, provider)

    request.app.state.provider_registry = registry

    return registry


def get_chat_provider(
    registry: Annotated[
        ProviderRegistry,
        Depends(get_provider_registry),
    ],
) -> ChatProvider:
    """Get the default chat provider."""

    return registry.get_default()
