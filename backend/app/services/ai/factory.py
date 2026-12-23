import httpx

from app.core.config import Settings
from app.services.ai.base import AIService
from app.services.ai.fake import FakeAIService
from app.services.ai.gemini import GeminiAIService
from app.services.ai.vieneu import VieNeuAIService


def build_ai_service(config: Settings) -> AIService:
    """Pick the AI provider from `AI_PROVIDER` ("fake" by default)."""
    if config.AI_PROVIDER != "gemini":
        return FakeAIService()
    gemini = GeminiAIService.from_settings(config)
    if config.AI_TTS_PROVIDER == "vieneu":
        return VieNeuAIService(
            gemini,
            httpx.Client(base_url=config.VIENEU_URL),
            voice=config.VIENEU_VOICE,
            timeout_seconds=config.AI_TTS_TIMEOUT_SECONDS,
            max_retries=config.AI_TTS_MAX_RETRIES,
        )
    return gemini
