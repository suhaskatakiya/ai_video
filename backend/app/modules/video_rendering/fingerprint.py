"""Canonical creative fingerprint helper preventing post-approval variation tampering."""

import hashlib
import json

from app.modules.ai.models import AdVariation


def compute_variation_creative_fingerprint(variation: AdVariation) -> str:
    """Compute a deterministic SHA-256 fingerprint of approved variation copy."""
    payload = {
        "opening_hook": variation.opening_hook,
        "caption_sequence": variation.caption_sequence or [],
        "cta": variation.cta,
        "creative_angle": variation.creative_angle,
        "claims_used": variation.claims_used or [],
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
