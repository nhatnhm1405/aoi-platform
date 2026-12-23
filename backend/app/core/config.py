import warnings
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    EmailStr,
    Field,
    HttpUrl,
    PostgresDsn,
    SecretStr,
    computed_field,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Use top level .env file (one level above ./backend/)
        env_file="../.env",
        env_ignore_empty=True,
        extra="ignore",
    )
    API_V1_STR: str = "/api/v1"
    CV_STORAGE_DIR: Path = Path.home() / ".aoi" / "cvs"
    SECRET_KEY: str
    # 60 minutes * 24 hours * 8 days = 8 days
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    FRONTEND_HOST: str = "http://localhost:5173"
    SESSION_SWEEP_INTERVAL_SECONDS: int = Field(default=60, gt=0)
    # Answers for the open turn are still accepted this long after ends_at.
    ANSWER_GRACE_SECONDS: int = Field(default=30, ge=0)
    INTERVIEW_MAX_FOLLOW_UPS: int = Field(default=2, ge=0)
    FASTAPI_ENV: Literal["development"] | None = None

    PROJECT_NAME: str
    SENTRY_DSN: HttpUrl | None = None
    DATABASE_URL: PostgresDsn

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _use_psycopg_driver(cls, value: str | PostgresDsn) -> str:
        database_url = str(value)
        for scheme in ("postgres://", "postgresql://"):
            if database_url.startswith(scheme):
                return database_url.replace(scheme, "postgresql+psycopg://", 1)
        return database_url

    SMTP_TLS: bool = True
    SMTP_SSL: bool = False
    SMTP_PORT: int = 587
    SMTP_HOST: str | None = None
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    EMAILS_FROM_EMAIL: EmailStr | None = None
    EMAILS_FROM_NAME: str | None = None

    @model_validator(mode="after")
    def _set_default_emails_from(self) -> Self:
        if not self.EMAILS_FROM_NAME:
            self.EMAILS_FROM_NAME = self.PROJECT_NAME
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def emails_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.EMAILS_FROM_EMAIL)

    # AI services (issue #10). "fake" needs no key and is used by all tests.
    AI_PROVIDER: Literal["fake", "gemini"] = "fake"
    # Limits per attempt, measured in issue #51. A candidate waits for speech to
    # text, the next question (rephrasing, follow-up) and text to speech.
    AI_STT_TIMEOUT_SECONDS: float = Field(default=8.0, gt=0)
    AI_STT_MAX_RETRIES: int = Field(default=1, ge=0, le=5)
    AI_QUESTION_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0)
    AI_QUESTION_MAX_RETRIES: int = Field(default=1, ge=0, le=5)
    AI_TTS_TIMEOUT_SECONDS: float = Field(default=8.0, gt=0)
    AI_TTS_MAX_RETRIES: int = Field(default=1, ge=0, le=5)
    # Evaluation and question suggestion.
    AI_TIMEOUT_SECONDS: float = Field(default=20.0, gt=0)
    AI_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    # Backend only; never returned by any endpoint.
    GEMINI_API_KEY: SecretStr | None = None
    # Chosen in the issue #10 spike (gemini-2.5-flash is closed to new keys).
    GEMINI_TEXT_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TTS_MODEL: str = "gemini-3.8-flash-lite-tts"
    # One default voice for the MVP (no voice selection).
    GEMINI_TTS_VOICE: str = "Kore"
    # Live speech to text of voice answers (issue #111, measured in #85).
    GEMINI_LIVE_MODEL: str = "gemini-3.5-transcribe-live"
    AI_LIVE_CONNECT_TIMEOUT_SECONDS: float = Field(default=5.0, gt=0)
    # Longest wait for the final text after the candidate stops.
    AI_LIVE_FINAL_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0)
    # Who speaks when AI_PROVIDER=gemini. "vieneu" needs the service of
    # compose.vieneu.yml.
    AI_TTS_PROVIDER: Literal["gemini", "vieneu"] = "vieneu"
    VIENEU_URL: str = "http://vieneu:8000"
    VIENEU_VOICE: str = "Hải Đăng"

    @model_validator(mode="after")
    def _require_gemini_key(self) -> Self:
        if self.AI_PROVIDER == "gemini" and not self.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is required when AI_PROVIDER=gemini")
        return self

    EMAIL_TEST_USER: EmailStr = "test@example.com"
    FIRST_SUPERUSER: EmailStr
    FIRST_SUPERUSER_PASSWORD: str

    def _check_default_secret(self, var_name: str, value: str | None) -> None:
        if value == "changethis":
            message = (
                f'The value of {var_name} is "changethis", '
                "for security, please change it, at least for deployments."
            )
            if self.FASTAPI_ENV == "development":
                warnings.warn(message, stacklevel=1)
            else:
                raise ValueError(message)

    @model_validator(mode="after")
    def _enforce_non_default_secrets(self) -> Self:
        self._check_default_secret("SECRET_KEY", self.SECRET_KEY)
        for host in self.DATABASE_URL.hosts():
            self._check_default_secret("DATABASE_URL password", host["password"])
        self._check_default_secret(
            "FIRST_SUPERUSER_PASSWORD", self.FIRST_SUPERUSER_PASSWORD
        )

        return self


settings = Settings()  # type: ignore # ty: ignore[unused-ignore-comment]
