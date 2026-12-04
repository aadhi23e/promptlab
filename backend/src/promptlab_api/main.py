from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import httpx
from fastapi import FastAPI

from promptlab_api.api.routes import chat, health


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application-scoped resources."""

    app.state.http_client = httpx.AsyncClient(
        limits=httpx.Limits(
            max_connections=20,
            max_keepalive_connections=10,
        ),
    )

    try:
        yield
    finally:
        await app.state.http_client.aclose()


app = FastAPI(
    title="PromptLab API",
    description=(
        "A lightweight LLM experimentation workbench "
        "for testing prompts and inspecting model responses."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(
    health.router,
    prefix="/api/v1",
    tags=["Health"],
)

app.include_router(
    chat.router,
    prefix="/api/v1",
    tags=["Chat"],
)
