from app.core.config import Settings
from app.services.ai.base import AIService
from app.services.ai.fake import FakeAIService
from app.services.ai.gemini import GeminiAIService


def build_ai_service(config: Settings) -> AIService:
    """Pick the AI provider from `AI_PROVIDER` ("fake" by default)."""
    if config.AI_PROVIDER == "gemini":
        return GeminiAIService.from_settings(config)
    return FakeAIService()
