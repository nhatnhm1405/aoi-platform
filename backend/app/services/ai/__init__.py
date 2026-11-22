"""AI services: the only layer that calls an AI provider (Gemini).

Other services depend on `AIService` and catch `AIUnavailableError` /
`AIInvalidResponseError`; they never import a provider SDK.
"""

from app.services.ai.base import (
    AIError,
    AIInvalidResponseError,
    AIService,
    AIUnavailableError,
)

__all__ = ["AIError", "AIInvalidResponseError", "AIService", "AIUnavailableError"]
