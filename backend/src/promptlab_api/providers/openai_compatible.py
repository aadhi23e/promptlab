from time import perf_counter
from uuid import uuid4

import httpx

from promptlab_api.core.config import Settings
from promptlab_api.providers.errors import (
    ProviderAuthenticationError,
    ProviderConnectionError,
    ProviderError,
    ProviderRateLimitError,
    ProviderResponseError,
    ProviderTimeoutError,
)
from promptlab_api.schemas.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    UsageMetadata,
)


class OpenAICompatibleProvider:
    """Client for APIs implementing the OpenAI chat completions format."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient,
    ) -> None:
        self.settings = settings
        self.client = client

    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        model = request.model or self.settings.provider_model

        if not model:
            raise ProviderError(
                "No model configured. Supply a model in the request "
                "or configure PROMPTLAB_PROVIDER_MODEL."
            )

        base_url = str(self.settings.provider_base_url).rstrip("/")
        endpoint = f"{base_url}/chat/completions"

        headers = {
            "Content-Type": "application/json",
        }

        api_key = self.settings.provider_api_key

        if api_key is not None:
            headers["Authorization"] = (
                f"Bearer {api_key.get_secret_value()}"
            )

        payload = {
            "model": model,
            "messages": [
                message.model_dump()
                for message in request.messages
            ],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": False,
        }

        start_time = perf_counter()

        try:
            response = await self.client.post(
                endpoint,
                headers=headers,
                json=payload,
                timeout=self.settings.provider_timeout_seconds,
            )

            response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                "The provider request timed out."
            ) from exc

        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code

            if status_code in (401, 403):
                raise ProviderAuthenticationError(
                    "The provider rejected the API credentials."
                ) from exc

            if status_code == 429:
                raise ProviderRateLimitError(
                    "The provider rate limit was exceeded."
                ) from exc

            raise ProviderError(
                f"The provider returned HTTP {status_code}."
            ) from exc

        except httpx.RequestError as exc:
            raise ProviderConnectionError(
                "Could not connect to the provider."
            ) from exc

        latency_ms = (perf_counter() - start_time) * 1000

        try:
            data = response.json()

            choice = data["choices"][0]
            message = choice["message"]

            content = message["content"]

            if not isinstance(content, str):
                raise ValueError("Unexpected message content.")

            raw_usage = data.get("usage")

            usage = None

            if isinstance(raw_usage, dict):
                usage = UsageMetadata(
                    prompt_tokens=raw_usage.get("prompt_tokens"),
                    completion_tokens=raw_usage.get("completion_tokens"),
                    total_tokens=raw_usage.get("total_tokens"),
                )

            return ChatCompletionResponse(
                id=data.get("id") or f"response-{uuid4().hex}",
                model=data.get("model") or model,
                content=content,
                finish_reason=choice.get("finish_reason"),
                usage=usage,
                latency_ms=latency_ms,
            )

        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderResponseError(
                "The provider returned an invalid response format."
            ) from exc