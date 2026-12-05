from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, SecretStr


class ProviderConnection(BaseModel):
    """Configuration for one user-defined provider connection."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=100)

    name: str = Field(min_length=1, max_length=100)

    adapter: Literal["openai-compatible"] = "openai-compatible"

    base_url: AnyHttpUrl

    api_key: SecretStr | None = None

    default_model: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    timeout_seconds: float = Field(
        default=120.0,
        gt=0,
        le=300,
    )

    max_tokens_parameter: Literal[
        "max_tokens",
        "max_completion_tokens",
    ] = "max_tokens"
