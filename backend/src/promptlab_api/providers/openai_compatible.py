import json
from collections.abc import AsyncIterator
from time import perf_counter
from uuid import uuid4

import httpx

from promptlab_api.providers.base import ProviderStreamEvent
from promptlab_api.providers.connection import ProviderConnection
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
        connection: ProviderConnection,
        client: httpx.AsyncClient,
    ) -> None:
        self.connection = connection
        self.client = client

    def _get_model(self, request: ChatCompletionRequest) -> str:
        model = request.model or self.connection.default_model

        if not model:
            raise ProviderError(
                "No model configured. Supply a model in the request "
                "or configure a default model for this connection."
            )

        return model

    def _get_headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
        }

        api_key = self.connection.api_key

        if api_key is not None:
            secret = api_key.get_secret_value().strip()

            if secret:
                headers["Authorization"] = f"Bearer {secret}"

        return headers

    def _get_endpoint(self) -> str:
        base_url = str(self.connection.base_url).rstrip("/")
        return f"{base_url}/chat/completions"

    def _get_payload(
        self,
        request: ChatCompletionRequest,
        model: str,
        *,
        stream: bool,
    ) -> dict:
        payload = {
            "model": model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "stream": stream,
        }

        payload[self.connection.max_tokens_parameter] = request.max_tokens
        if request.top_p is not None:
            payload["top_p"] = request.top_p
        if request.reasoning_effort is not None:
            payload["reasoning_effort"] = request.reasoning_effort

        return payload

    @staticmethod
    def _raise_provider_error(exc: httpx.HTTPStatusError) -> None:
        status_code = exc.response.status_code

        try:
            error_body = exc.response.json()
        except ValueError:
            error_body = exc.response.text[:1000]

        if isinstance(error_body, dict):
            error_message = error_body.get("error", error_body)
        else:
            error_message = error_body

        detail = f"The provider returned HTTP {status_code}: {error_message}"

        if status_code in (401, 403):
            raise ProviderAuthenticationError(detail) from exc

        if status_code == 429:
            raise ProviderRateLimitError(detail) from exc

        raise ProviderError(detail) from exc

    @staticmethod
    def _parse_usage(data: dict) -> UsageMetadata | None:
        raw_usage = data.get("usage")

        if not isinstance(raw_usage, dict):
            return None

        return UsageMetadata(
            prompt_tokens=raw_usage.get("prompt_tokens"),
            completion_tokens=raw_usage.get("completion_tokens"),
            total_tokens=raw_usage.get("total_tokens"),
        )

    async def complete(
        self,
        request: ChatCompletionRequest,
    ) -> ChatCompletionResponse:
        model = self._get_model(request)

        payload = self._get_payload(
            request,
            model,
            stream=False,
        )

        start_time = perf_counter()

        try:
            response = await self.client.post(
                self._get_endpoint(),
                headers=self._get_headers(),
                json=payload,
                timeout=self.connection.timeout_seconds,
            )

            response.raise_for_status()

        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("The provider request timed out.") from exc

        except httpx.HTTPStatusError as exc:
            self._raise_provider_error(exc)

        except httpx.RequestError as exc:
            raise ProviderConnectionError("Could not connect to the provider.") from exc

        latency_ms = (perf_counter() - start_time) * 1000

        try:
            data = response.json()
            choice = data["choices"][0]
            message = choice["message"]
            content = message["content"]

            if not isinstance(content, str):
                raise ValueError("Unexpected message content.")

            return ChatCompletionResponse(
                id=data.get("id") or f"response-{uuid4().hex}",
                model=data.get("model") or model,
                content=content,
                finish_reason=choice.get("finish_reason"),
                usage=self._parse_usage(data),
                latency_ms=latency_ms,
            )

        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderResponseError(
                "The provider returned an invalid response format."
            ) from exc

    async def stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[ProviderStreamEvent]:
        model = self._get_model(request)

        payload = self._get_payload(
            request,
            model,
            stream=True,
        )

        try:
            async with self.client.stream(
                "POST",
                self._get_endpoint(),
                headers=self._get_headers(),
                json=payload,
                timeout=self.connection.timeout_seconds,
            ) as response:
                if response.is_error:
                    await response.aread()
                    response.raise_for_status()

                async for line in response.aiter_lines():
                    if not line or line.startswith(":"):
                        continue

                    if not line.startswith("data:"):
                        continue

                    data = line[5:].strip()

                    if data == "[DONE]":
                        break

                    try:
                        chunk = json.loads(data)
                        choices = chunk.get("choices", [])
                        usage = self._parse_usage(chunk)

                        if not choices:
                            if usage is not None:
                                yield ProviderStreamEvent(usage=usage)
                            continue

                        choice = choices[0]
                        delta = choice.get("delta", {})
                        content = delta.get("content") or ""

                        if not isinstance(content, str):
                            raise ValueError("Unexpected streamed content.")

                        yield ProviderStreamEvent(
                            delta=content,
                            finish_reason=choice.get("finish_reason"),
                            usage=usage,
                        )

                    except (
                        json.JSONDecodeError,
                        ValueError,
                        TypeError,
                        KeyError,
                        IndexError,
                    ) as exc:
                        raise ProviderResponseError(
                            "The provider returned an invalid stream event."
                        ) from exc

        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                "The provider streaming request timed out."
            ) from exc

        except httpx.HTTPStatusError as exc:
            self._raise_provider_error(exc)

        except httpx.RequestError as exc:
            raise ProviderConnectionError("Could not connect to the provider.") from exc
