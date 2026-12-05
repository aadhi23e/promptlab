from pydantic import SecretStr

from promptlab_api.core.config import Settings

from promptlab_api.core.config import BACKEND_ROOT


def test_backend_root_points_to_backend_directory() -> None:
    assert (BACKEND_ROOT / "pyproject.toml").exists()


def test_default_settings(monkeypatch) -> None:
    monkeypatch.delenv("PROMPTLAB_PROVIDER_BASE_URL", raising=False)
    monkeypatch.delenv("PROMPTLAB_PROVIDER_API_KEY", raising=False)
    monkeypatch.delenv("PROMPTLAB_PROVIDER_MODEL", raising=False)
    monkeypatch.delenv("PROMPTLAB_PROVIDER_TIMEOUT_SECONDS", raising=False)

    settings = Settings(_env_file=None)

    assert str(settings.provider_base_url).rstrip("/") == "https://api.openai.com/v1"
    assert settings.provider_api_key is None
    assert settings.provider_model is None
    assert settings.provider_timeout_seconds == 30.0


def test_environment_variables_are_loaded(monkeypatch) -> None:
    monkeypatch.setenv(
        "PROMPTLAB_PROVIDER_BASE_URL",
        "https://example.com/v1",
    )
    monkeypatch.setenv(
        "PROMPTLAB_PROVIDER_API_KEY",
        "test-secret-key",
    )
    monkeypatch.setenv(
        "PROMPTLAB_PROVIDER_MODEL",
        "test-model",
    )
    monkeypatch.setenv(
        "PROMPTLAB_PROVIDER_TIMEOUT_SECONDS",
        "60",
    )

    settings = Settings(_env_file=None)

    assert str(settings.provider_base_url) == "https://example.com/v1"
    assert isinstance(settings.provider_api_key, SecretStr)
    assert settings.provider_api_key.get_secret_value() == "test-secret-key"
    assert settings.provider_model == "test-model"
    assert settings.provider_timeout_seconds == 60.0


def test_env_file_is_loaded(tmp_path) -> None:
    env_file = tmp_path / ".env"

    env_file.write_text(
        "PROMPTLAB_PROVIDER_MODEL=env-file-model\n"
        "PROMPTLAB_PROVIDER_TIMEOUT_SECONDS=45\n",
        encoding="utf-8",
    )

    settings = Settings(_env_file=env_file)

    assert settings.provider_model == "env-file-model"
    assert settings.provider_timeout_seconds == 45.0


def test_default_max_tokens_parameter() -> None:
    settings = Settings(_env_file=None)

    assert settings.provider_max_tokens_parameter == "max_tokens"


def test_custom_max_tokens_parameter() -> None:
    settings = Settings(
        _env_file=None,
        provider_max_tokens_parameter="max_completion_tokens",
    )

    assert settings.provider_max_tokens_parameter == "max_completion_tokens"
