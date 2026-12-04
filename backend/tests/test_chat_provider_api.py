from fastapi.testclient import TestClient

from promptlab_api.api.dependencies import get_chat_provider
from promptlab_api.main import app
from promptlab_api.providers.mock import MockChatProvider


def test_non_streaming_completion() -> None:
    app.dependency_overrides[get_chat_provider] = MockChatProvider

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/chat/completions",
                json={
                    "messages": [
                        {
                            "role": "user",
                            "content": "Hello PromptLab!",
                        }
                    ],
                    "stream": False,
                },
            )

        assert response.status_code == 200

        data = response.json()

        assert data["model"] == "mock-model"
        assert data["content"] == ("This is a mock response from PromptLab.")

    finally:
        app.dependency_overrides.clear()


def test_streaming_completion() -> None:
    app.dependency_overrides[get_chat_provider] = MockChatProvider

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/chat/completions",
                json={
                    "messages": [
                        {
                            "role": "user",
                            "content": "Hello PromptLab!",
                        }
                    ],
                    "stream": True,
                },
            )

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert '"delta": "This "' in response.text
        assert '"delta": "is "' in response.text
        assert '"type": "done"' in response.text
        assert "data: [DONE]" in response.text

    finally:
        app.dependency_overrides.clear()
