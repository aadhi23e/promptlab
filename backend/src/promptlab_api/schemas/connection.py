from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, SecretStr


class ConnectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    adapter: Literal["openai-compatible"] = "openai-compatible"
    base_url: AnyHttpUrl
    api_key: SecretStr | None = None
    default_model: str | None = Field(default=None, min_length=1, max_length=200)
    timeout_seconds: float = Field(default=120, gt=0, le=300)
    max_tokens_parameter: Literal["max_tokens", "max_completion_tokens"] = "max_tokens"


class ConnectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    base_url: AnyHttpUrl | None = None
    api_key: SecretStr | None = None
    default_model: str | None = Field(default=None, min_length=1, max_length=200)
    timeout_seconds: float | None = Field(default=None, gt=0, le=300)
    max_tokens_parameter: Literal["max_tokens", "max_completion_tokens"] | None = None


class ConnectionResponse(BaseModel):
    id: str
    name: str
    adapter: str
    base_url: str
    default_model: str | None
    timeout_seconds: float
    max_tokens_parameter: str
    has_api_key: bool
    created_at: str
    updated_at: str


class ConnectionTestResponse(BaseModel):
    success: bool
    message: str
    models: list[str] = []
