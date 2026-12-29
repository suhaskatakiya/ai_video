"""Gemini API integration architecture and adapter contract.

Concrete SDK calls will be added in Phase 4 once `GEMINI_API_KEY` is configured.
Prompt templates must always enforce FrameTest AI's authenticity rule: never
invent product capabilities or unsupported claims beyond verified product facts.
"""

from abc import ABC, abstractmethod

from app.core.config import Settings
from app.core.exceptions import ExternalServiceUnavailableError
from app.modules.ai.schemas import GroundedVariationRequest


class CreativeAIProvider(ABC):
    """Provider-agnostic interface for grounded ad copy generation."""

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    async def generate_variations(self, request: GroundedVariationRequest) -> dict[str, object]: ...


class GeminiCreativeAdapter(CreativeAIProvider):
    """Google Gemini API adapter stub (never fabricates AI responses)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def is_configured(self) -> bool:
        return self._settings.is_gemini_configured

    async def generate_variations(self, request: GroundedVariationRequest) -> dict[str, object]:
        raise ExternalServiceUnavailableError(
            "gemini_ai",
            "Gemini creative generation is not yet active (scheduled for Phase 4).",
        )
