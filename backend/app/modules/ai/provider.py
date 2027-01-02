"""Creative AI provider abstraction, real Gemini REST adapter, and deterministic test mock."""

import asyncio
import json
import logging
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx
from fastapi import Depends
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    AppException,
    ExternalServiceUnavailableError,
    RateLimitExceededError,
)
from app.modules.ai.prompting import (
    PROMPT_VERSION,
    SYSTEM_INSTRUCTION,
    build_user_prompt,
    gemini_response_schema,
)
from app.modules.ai.schemas import (
    CaptionSegment,
    GeneratedCreativePayload,
    GeneratedVariationItem,
    GroundedVariationRequest,
    ProviderGenerationResult,
)

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class CreativeAIProvider(ABC):
    """Provider-agnostic interface for grounded ad copy generation."""

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    async def generate_variations(
        self, request: GroundedVariationRequest
    ) -> ProviderGenerationResult: ...


class GeminiCreativeAdapter(CreativeAIProvider):
    """Google Gemini API adapter using structured JSON output, timeouts, and retries.

    API keys are passed exclusively in the `x-goog-api-key` HTTP header (never in URLs
    or logs). Raises `ExternalServiceUnavailableError` when `GEMINI_API_KEY` is unset.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._transport = transport

    def is_configured(self) -> bool:
        return self._settings.is_gemini_configured

    def _endpoint_url(self) -> str:
        base = self._settings.gemini_api_base_url.rstrip("/")
        model = self._settings.gemini_model.strip()
        return f"{base}/models/{model}:generateContent"

    def _build_request_body(self, request: GroundedVariationRequest) -> dict[str, Any]:
        return {
            "systemInstruction": {
                "parts": [{"text": SYSTEM_INSTRUCTION}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": build_user_prompt(request)}],
                }
            ],
            "generationConfig": {
                "temperature": self._settings.gemini_temperature,
                "responseMimeType": "application/json",
                "responseSchema": gemini_response_schema(),
            },
        }

    @staticmethod
    def _extract_json_payload(data: dict[str, Any]) -> dict[str, Any]:
        candidates = data.get("candidates") or []
        if not candidates:
            raise AppException(
                "Gemini did not return any generation candidates.",
                status_code=502,
                error_code="ai_empty_response",
            )
        parts = candidates[0].get("content", {}).get("parts") or []
        text_content = "".join(str(part.get("text", "")) for part in parts).strip()
        if not text_content:
            raise AppException(
                "Gemini returned an empty content payload.",
                status_code=502,
                error_code="ai_empty_response",
            )
        try:
            parsed = json.loads(text_content)
        except json.JSONDecodeError as exc:
            raise AppException(
                "Gemini returned malformed JSON output.",
                status_code=502,
                error_code="ai_invalid_json",
            ) from exc
        if not isinstance(parsed, dict):
            raise AppException(
                "Gemini JSON output must be an object.",
                status_code=502,
                error_code="ai_invalid_json",
            )
        return parsed

    async def generate_variations(
        self, request: GroundedVariationRequest
    ) -> ProviderGenerationResult:
        if not self.is_configured():
            raise ExternalServiceUnavailableError(
                "gemini_ai",
                "GEMINI_API_KEY is not configured on the backend server.",
            )

        url = self._endpoint_url()
        body = self._build_request_body(request)
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._settings.gemini_api_key.strip(),
        }
        max_attempts = 1 + self._settings.gemini_max_retries
        started = time.perf_counter()
        last_error: Exception | None = None

        async with httpx.AsyncClient(
            timeout=self._settings.gemini_timeout_seconds,
            transport=self._transport,
        ) as client:
            for attempt in range(max_attempts):
                try:
                    response = await client.post(url, headers=headers, json=body)
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = exc
                    logger.warning(
                        "Gemini transport/timeout error (attempt %d/%d): %s",
                        attempt + 1,
                        max_attempts,
                        exc.__class__.__name__,
                    )
                    if attempt + 1 < max_attempts:
                        delay = self._settings.gemini_retry_backoff_seconds * (2**attempt)
                        await asyncio.sleep(delay)
                        continue
                    raise ExternalServiceUnavailableError(
                        "gemini_ai",
                        "Gemini API request timed out or could not be reached.",
                    ) from exc

                if response.status_code in _RETRYABLE_STATUS_CODES:
                    logger.warning(
                        "Gemini retryable HTTP %d (attempt %d/%d)",
                        response.status_code,
                        attempt + 1,
                        max_attempts,
                    )
                    if attempt + 1 < max_attempts:
                        delay = self._settings.gemini_retry_backoff_seconds * (2**attempt)
                        await asyncio.sleep(delay)
                        continue
                    if response.status_code == 429:
                        raise RateLimitExceededError(retry_after_seconds=30)
                    raise ExternalServiceUnavailableError(
                        "gemini_ai",
                        f"Gemini API is temporarily unavailable (HTTP {response.status_code}).",
                    )

                if response.status_code >= 400:
                    logger.error("Gemini API error HTTP %d", response.status_code)
                    raise ExternalServiceUnavailableError(
                        "gemini_ai",
                        f"Gemini API rejected the request (HTTP {response.status_code}).",
                    )

                latency_ms = int((time.perf_counter() - started) * 1000)
                response_json = response.json()
                raw_payload = self._extract_json_payload(response_json)

                try:
                    validated = GeneratedCreativePayload.model_validate(raw_payload)
                except ValidationError as exc:
                    raise AppException(
                        "Gemini output did not match the required structured schema.",
                        status_code=502,
                        error_code="ai_schema_validation_failed",
                        details={"fields": [e.get("msg", "") for e in exc.errors()]},
                    ) from exc

                usage = response_json.get("usageMetadata")
                usage_dict = usage if isinstance(usage, dict) else None
                logger.info(
                    "Gemini generation completed (model=%s, prompt_version=%s, latency_ms=%d, "
                    "prompt_tokens=%s, output_tokens=%s)",
                    self._settings.gemini_model,
                    PROMPT_VERSION,
                    latency_ms,
                    usage_dict.get("promptTokenCount") if usage_dict else None,
                    usage_dict.get("candidatesTokenCount") if usage_dict else None,
                )
                return ProviderGenerationResult(
                    payload=validated,
                    provider="gemini",
                    model=self._settings.gemini_model,
                    prompt_version=PROMPT_VERSION,
                    token_usage=usage_dict,
                    latency_ms=latency_ms,
                    raw_output=raw_payload,
                )

        raise ExternalServiceUnavailableError(
            "gemini_ai",
            f"Gemini API request failed after {max_attempts} attempts.",
        ) from last_error


class DeterministicMockCreativeProvider(CreativeAIProvider):
    """Deterministic provider strictly for automated tests (never used in production)."""

    def __init__(self, *, override_payload: GeneratedCreativePayload | None = None) -> None:
        self._override_payload = override_payload

    def is_configured(self) -> bool:
        return True

    async def generate_variations(
        self, request: GroundedVariationRequest
    ) -> ProviderGenerationResult:
        if self._override_payload is not None:
            return ProviderGenerationResult(
                payload=self._override_payload,
                provider="deterministic_mock",
                model="mock-grounded-v1",
                prompt_version=PROMPT_VERSION,
                token_usage={"promptTokenCount": 120, "candidatesTokenCount": 240},
                latency_ms=12,
                raw_output=self._override_payload.model_dump(),
            )

        grounded_items = [*request.approved_claims, *request.verified_facts]
        if not grounded_items:
            payload = GeneratedCreativePayload(
                insufficient_evidence=True,
                evidence_gap_reason=(
                    "No verified facts or approved claims were supplied for this product."
                ),
                variations=[],
            )
            return ProviderGenerationResult(
                payload=payload,
                provider="deterministic_mock",
                model="mock-grounded-v1",
                prompt_version=PROMPT_VERSION,
                token_usage={"promptTokenCount": 60, "candidatesTokenCount": 40},
                latency_ms=5,
                raw_output=payload.model_dump(),
            )

        primary_claim = grounded_items[0]
        secondary_claim = grounded_items[1] if len(grounded_items) > 1 else grounded_items[0]
        product = request.product_name

        variations = [
            GeneratedVariationItem(
                opening_hook=f"Looking closely at {product}: {primary_claim}.",
                caption_sequence=[
                    CaptionSegment(order=1, start_seconds=0.0, end_seconds=3.0, text=primary_claim),
                    CaptionSegment(
                        order=2,
                        start_seconds=3.0,
                        end_seconds=7.0,
                        text=f"See the original {product} demo in real use.",
                    ),
                ],
                cta=f"Explore {product}",
                creative_angle="Direct feature proof",
                rationale="Leads immediately with the first verified merchant fact.",
                claims_used=[primary_claim],
            ),
            GeneratedVariationItem(
                opening_hook=f"Before you buy, see how {product} handles everyday use.",
                caption_sequence=[
                    CaptionSegment(
                        order=1,
                        start_seconds=0.0,
                        end_seconds=3.0,
                        text=f"{secondary_claim}.",
                    ),
                    CaptionSegment(
                        order=2,
                        start_seconds=3.0,
                        end_seconds=7.5,
                        text="Original demonstration footage preserved verbatim.",
                    ),
                ],
                cta=f"View details for {product}",
                creative_angle="Everyday utility",
                rationale="Frames the verified detail around practical buyer evaluation.",
                claims_used=[secondary_claim],
            ),
            GeneratedVariationItem(
                opening_hook=f"One real demo of {product} — starting with {primary_claim}.",
                caption_sequence=[
                    CaptionSegment(
                        order=1,
                        start_seconds=0.0,
                        end_seconds=3.0,
                        text=f"{product}: {primary_claim}",
                    ),
                    CaptionSegment(
                        order=2,
                        start_seconds=3.0,
                        end_seconds=7.0,
                        text=f"Also noted: {secondary_claim}.",
                    ),
                ],
                cta=f"Learn more about {product}",
                creative_angle="Side-by-side detail highlight",
                rationale="Pairs verified specs clearly while avoiding exaggerated wording.",
                claims_used=list(dict.fromkeys([primary_claim, secondary_claim])),
            ),
        ]

        payload = GeneratedCreativePayload(insufficient_evidence=False, variations=variations)
        return ProviderGenerationResult(
            payload=payload,
            provider="deterministic_mock",
            model="mock-grounded-v1",
            prompt_version=PROMPT_VERSION,
            token_usage={"promptTokenCount": 140, "candidatesTokenCount": 310},
            latency_ms=14,
            raw_output=payload.model_dump(),
        )


def get_creative_ai_provider(settings: Settings = Depends(get_settings)) -> CreativeAIProvider:
    """FastAPI dependency returning the live Gemini adapter."""
    return GeminiCreativeAdapter(settings)
