from fastapi import FastAPI

from promptlab_api.api.routes import chat, health

app = FastAPI(
    title="PromptLab API",
    description="Backend API for the PromptLab LLM experimentation workbench.",
    version="0.1.0",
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
