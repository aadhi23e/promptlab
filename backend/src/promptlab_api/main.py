
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from promptlab_api.api.routes import (
    chat,
    connections,
    conversations,
    health,
    messages,
)
from promptlab_api.database.engine import (
    close_database,
    initialize_database,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await initialize_database()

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
        await close_database()


app = FastAPI(
    title="PromptLab API",
    description=(
        "A lightweight LLM experimentation workbench "
        "for testing prompts and inspecting model responses."
    ),
    version="0.1.0",
    lifespan=lifespan,
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# API routes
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

app.include_router(
    conversations.router,
    prefix="/api/v1/conversations",
    tags=["Conversations"],
)

app.include_router(
    messages.router,
    prefix="/api/v1/conversations",
    tags=["Messages"],
)

app.include_router(
    connections.router,
    prefix="/api/v1/connections",
    tags=["Connections"],
)
