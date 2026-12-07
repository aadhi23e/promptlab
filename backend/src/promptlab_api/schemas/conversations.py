from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ConversationMessageCreate(BaseModel):
    """A new user message sent to an existing conversation."""

    model_config = ConfigDict(extra="forbid")

    connection_id: str = Field(min_length=1, max_length=100)
    model: str | None = Field(default=None, min_length=1, max_length=200)

    content: str = Field(min_length=1, max_length=100_000)

    temperature: float = Field(
        default=0.7,
        ge=0.0,
        le=2.0,
        allow_inf_nan=False,
    )

    max_tokens: int = Field(default=1000, ge=1, le=16_384)

    top_p: float | None = Field(
        default=None,
        gt=0.0,
        le=1.0,
        allow_inf_nan=False,
    )

    top_k: int | None = Field(default=None, ge=1, le=1000)

    reasoning_effort: str | None = Field(default=None)

    stream: bool = True

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message content cannot contain only whitespace.")
        return value

    @field_validator("connection_id", "model")
    @classmethod
    def validate_names(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Value cannot contain only whitespace.")
        return value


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