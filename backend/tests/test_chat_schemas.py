#uv run pytest tests/test_chat_schemas.py -v
import pytest
from pydantic import ValidationError

from promptlab_api.schemas.chat import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    UsageMetadata,
)


def test_valid_chat_message() -> None:
    message = ChatMessage(
        role="user",
        content="Explain Python async.",
    )

    assert message.role == "user"
    assert message.content == "Explain Python async."


def test_invalid_message_role() -> None:
    with pytest.raises(ValidationError):
        ChatMessage(
            role="admin",
            content="Hello",
        )


def test_whitespace_only_message_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ChatMessage(
            role="user",
            content="   ",
        )


def test_request_defaults() -> None:
    request = ChatCompletionRequest(
        messages=[
            ChatMessage(
                role="user",
                content="Hello",
            )
        ]
    )

    assert request.model is None
    assert request.temperature == 0.7
    assert request.max_tokens == 1000
    assert request.stream is False


def test_temperature_out_of_range() -> None:
    with pytest.raises(ValidationError):
        ChatCompletionRequest(
            messages=[
                ChatMessage(role="user", content="Hello")
            ],
            temperature=3.0,
        )


def test_empty_messages_are_rejected() -> None:
    with pytest.raises(ValidationError):
        ChatCompletionRequest(messages=[])


def test_unknown_request_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ChatCompletionRequest.model_validate(
            {
                "messages": [
                    {"role": "user", "content": "Hello"}
                ],
                "unexpected_setting": True,
            }
        )


def test_valid_usage_metadata() -> None:
    usage = UsageMetadata(
        prompt_tokens=20,
        completion_tokens=50,
        total_tokens=70,
    )

    assert usage.total_tokens == 70


def test_completion_response() -> None:
    response = ChatCompletionResponse(
        id="response-123",
        model="example-model",
        content="Hello!",
        finish_reason="stop",
        usage=UsageMetadata(
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15,
        ),
        latency_ms=250.5,
    )

    assert response.content == "Hello!"
    assert response.usage is not None
    assert response.usage.total_tokens == 15