from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from app.api.deps import get_ai_service
from app.core.config import Settings, settings
from app.services.ai.audio import DEFAULT_PCM_RATE, pcm_rate_from_mime
from app.services.ai.factory import build_ai_service
from app.services.ai.fake import FakeAIService
from app.services.ai.gemini import GeminiAIService


def _required_settings() -> dict[str, Any]:
    # `_env_file=None`: ignore any local .env so only these values count.
    return {
        "_env_file": None,
        "PROJECT_NAME": "AOI test",
        "SECRET_KEY": "test-secret",
        "DATABASE_URL": "postgresql://postgres:test@localhost:5432/app",
        "FIRST_SUPERUSER": "admin@example.com",
        "FIRST_SUPERUSER_PASSWORD": "test-password",
    }


def test_fake_is_the_default_provider() -> None:
    config = Settings(**_required_settings())
    assert config.AI_PROVIDER == "fake"
    assert isinstance(build_ai_service(config), FakeAIService)


def test_tests_run_with_the_fake_provider() -> None:
    assert isinstance(get_ai_service(), FakeAIService)


def test_gemini_requires_api_key() -> None:
    with pytest.raises(ValidationError, match="GEMINI_API_KEY"):
        Settings(
            AI_PROVIDER="gemini",
            GEMINI_API_KEY=None,
            **_required_settings(),
        )


def test_gemini_provider_is_built_from_settings() -> None:
    config = settings.model_copy(
        update={
            "AI_PROVIDER": "gemini",
            "AI_TTS_PROVIDER": "gemini",
            "GEMINI_API_KEY": SecretStr("test-key"),
        }
    )
    assert isinstance(build_ai_service(config), GeminiAIService)


def test_gemini_from_settings_without_key_fails() -> None:
    config = settings.model_copy(update={"GEMINI_API_KEY": None})
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        GeminiAIService.from_settings(config)


def test_api_key_is_hidden_when_printed() -> None:
    config = settings.model_copy(update={"GEMINI_API_KEY": SecretStr("test-key")})
    assert "test-key" not in repr(config)
    assert "test-key" not in str(config.model_dump())


def test_pcm_rate_from_mime() -> None:
    assert pcm_rate_from_mime("audio/L16;codec=pcm;rate=16000") == 16000
    assert pcm_rate_from_mime("audio/L16") == DEFAULT_PCM_RATE
