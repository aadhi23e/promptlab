from fastapi.testclient import TestClient

from promptlab_api.main import app

client = TestClient(app)


def test_create_chat_completion() -> None:
    response = client.post(
        "/api/v1/chat/completions",
        json={
            "messages": [
                {
                    "role": "user",
                    "content": "Explain Python async.",
                }
            ],
            "temperature": 0.7,
            "max_tokens": 1000,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"].startswith("response-")
    assert data["model"] == "mock-model"
    assert data["content"] == "This is a mock response from PromptLab."
    assert data["finish_reason"] == "stop"
    assert data["latency_ms"] >= 0


def test_invalid_temperature_is_rejected() -> None:
    response = client.post(
        "/api/v1/chat/completions",
        json={
            "messages": [
                {
                    "role": "user",
                    "content": "Hello",
                }
            ],
            "temperature": 5.0,
        },
    )

    assert response.status_code == 422


def test_empty_messages_are_rejected() -> None:
    response = client.post(
        "/api/v1/chat/completions",
        json={
            "messages": [],
        },
    )

    assert response.status_code == 422


def test_unknown_field_is_rejected() -> None:
    response = client.post(
        "/api/v1/chat/completions",
        json={
            "messages": [
                {
                    "role": "user",
                    "content": "Hello",
                }
            ],
            "unknown_parameter": True,
        },
    )

    assert response.status_code == 422
