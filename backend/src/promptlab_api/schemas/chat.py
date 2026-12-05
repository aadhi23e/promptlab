from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatMessage(BaseModel):
    """A single message in an LLM conversation."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=100_000)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot contain only whitespace.")

        return value


class ChatCompletionRequest(BaseModel):
    """Request payload for generating an LLM completion."""

    model_config = ConfigDict(extra="forbid")

    connection_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    model: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    messages: list[ChatMessage] = Field(
        min_length=1,
        max_length=100,
    )

    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        allow_inf_nan=False,
    )

    max_tokens: int = Field(
        default=1000,
        ge=1,
        le=16_384,
    )

    reasoning_effort: (
        Literal[
            "minimal",
            "low",
            "medium",
            "high",
        ]
        | None
    ) = None

    stream: bool = False

    @field_validator("model", "connection_id")
    @classmethod
    def validate_optional_names(
        cls,
        value: str | None,
    ) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Value cannot contain only whitespace.")

        return value


class UsageMetadata(BaseModel):
    """Token usage information returned by the provider."""

    model_config = ConfigDict(extra="forbid")

    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)


class ChatCompletionResponse(BaseModel):
    """Normalized completion response returned by PromptLab."""

    model_config = ConfigDict(extra="forbid")

    id: str
    model: str
    content: str
    finish_reason: str | None = None
    usage: UsageMetadata | None = None
    latency_ms: float = Field(ge=0)
