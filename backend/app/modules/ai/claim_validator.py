"""Deterministic independent claim & authenticity validator for AI-generated variations.

Never trusts the LLM's self-reported compliance. Checks every generated opening hook,
caption segment, CTA, and referenced claim against the product's verified facts,
approved claims, prohibited claims, and unsupported claim risk patterns.
"""

import re
from dataclasses import dataclass
from typing import Any

from app.modules.ai.models import VariationValidationStatus
from app.modules.ai.schemas import GeneratedVariationItem, ValidationIssue

_CERTIFICATION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bfda[\s-]*(approved|cleared|certified)\b", re.I),
    re.compile(r"\busda[\s-]*organic\b", re.I),
    re.compile(r"\b(ce|iso|ul|nsf)[\s-]*certified\b", re.I),
    re.compile(
        r"\b(doctor|dermatologist|dentist|vet|expert)[\s-]*(recommended|approved|tested)\b",
        re.I,
    ),
    re.compile(r"\bclinically[\s-]*(proven|tested)\b", re.I),
    re.compile(r"\b(award[\s-]*winning|patented|#\s*1\s*(rated|seller|choice))\b", re.I),
]

_GUARANTEE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b100%\s*\w+", re.I),
    re.compile(r"\b(guaranteed|risk[\s-]*free|money[\s-]*back)\b", re.I),
    re.compile(r"\blifetime[\s-]*(warranty|guarantee)\b", re.I),
    re.compile(r"\b(unbreakable|indestructible|zero[\s-]*spills?\s+ever|miracle)\b", re.I),
]

_STATISTIC_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b\d+(?:\.\d+)?%\b"),
    re.compile(r"\b\d+(?:\.\d+)?x\b", re.I),
    re.compile(r"#\d+\b"),
    re.compile(
        r"\b(?:in|under)\s+\d+(?:\.\d+)?\s*(?:seconds?|secs?|minutes?|mins?|hours?)\b",
        re.I,
    ),
    re.compile(r"\b(?:lasts?|saves?|reduces?|increases?|boosts?)\s+(?:up\s+to\s+)?\d+\s*\w+", re.I),
]


@dataclass(frozen=True)
class VariationValidationResult:
    status: VariationValidationStatus
    issues: list[ValidationIssue]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9%#]+", " ", text.lower())).strip()


def _has_sufficient_evidence(verified_facts: list[str], approved_claims: list[str]) -> bool:
    return any(item.strip() for item in verified_facts) or any(
        item.strip() for item in approved_claims
    )


def _match_in_allowed_corpus(phrase: str, normalized_allowed: list[str]) -> bool:
    norm_phrase = _normalize(phrase)
    if not norm_phrase:
        return True
    for allowed in normalized_allowed:
        if not allowed:
            continue
        if norm_phrase == allowed or norm_phrase in allowed or allowed in norm_phrase:
            return True
    return False


def _token_supported(matched: str, allowed_blob: str) -> bool:
    norm_match = _normalize(matched)
    return bool(norm_match and norm_match in allowed_blob)


def validate_variation(
    variation: GeneratedVariationItem,
    *,
    verified_facts: list[str],
    approved_claims: list[str],
    prohibited_claims: list[str],
    prompt_injection_flags: list[str] | None = None,
    duplicate_hook: bool = False,
) -> VariationValidationResult:
    """Validate one AI-generated variation deterministically."""
    issues: list[ValidationIssue] = []

    if not _has_sufficient_evidence(verified_facts, approved_claims):
        issues.append(
            ValidationIssue(
                severity="error",
                code="insufficient_evidence",
                field="grounding_truth",
                message=(
                    "Product has no verified facts or approved claims. Add verified evidence "
                    "before generating advertising copy."
                ),
            )
        )
        return VariationValidationResult(
            status=VariationValidationStatus.INSUFFICIENT_EVIDENCE,
            issues=issues,
        )

    allowed_raw = [c.strip() for c in [*verified_facts, *approved_claims] if c.strip()]
    normalized_allowed = [_normalize(c) for c in allowed_raw]
    allowed_blob = " | ".join(normalized_allowed)

    # Combine all generated customer-facing text fields for scanning
    text_segments: list[tuple[str, str]] = [
        ("opening_hook", variation.opening_hook),
        ("cta", variation.cta),
        ("creative_angle", variation.creative_angle),
    ]
    for seg in variation.caption_sequence:
        text_segments.append((f"caption_sequence[{seg.order}]", seg.text))

    # 1. Prohibited claims check (blocking error)
    for raw_prohibited in prohibited_claims:
        norm_prohibited = _normalize(raw_prohibited)
        if not norm_prohibited:
            continue
        for field_name, content in text_segments:
            if norm_prohibited in _normalize(content):
                issues.append(
                    ValidationIssue(
                        severity="error",
                        code="prohibited_claim_detected",
                        field=field_name,
                        message=(
                            f"Contains prohibited claim '{raw_prohibited}'. Remove or revise "
                            "before approval."
                        ),
                        matched_text=raw_prohibited,
                    )
                )

    # 2. Verify every claim listed in `claims_used` traces to verified facts or approved claims
    for claim in variation.claims_used:
        if not _match_in_allowed_corpus(claim, normalized_allowed):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="unverified_claim_used",
                    field="claims_used",
                    message=(
                        f"Referenced claim '{claim}' is not found in verified facts or "
                        "approved claims."
                    ),
                    matched_text=claim,
                )
            )

    # 3. Scan for unsupported certifications, guarantees, and numeric statistics
    pattern_groups = [
        ("unsupported_certification", _CERTIFICATION_PATTERNS, "certification or award claim"),
        ("unsupported_guarantee", _GUARANTEE_PATTERNS, "guarantee or absolute claim"),
        ("unsupported_statistic", _STATISTIC_PATTERNS, "numeric statistic or performance claim"),
    ]
    for code, patterns, label in pattern_groups:
        for field_name, content in text_segments:
            for pattern in patterns:
                for match in pattern.finditer(content):
                    matched_text = match.group(0)
                    if not _token_supported(matched_text, allowed_blob):
                        issues.append(
                            ValidationIssue(
                                severity="error",
                                code=code,
                                field=field_name,
                                message=(
                                    f"Potential unsupported {label} ('{matched_text}') not "
                                    "supported by verified facts or approved claims."
                                ),
                                matched_text=matched_text,
                            )
                        )

    # 4. Warning when no claims_used were cited
    if not variation.claims_used:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="no_claims_cited",
                field="claims_used",
                message=(
                    "Variation did not explicitly cite which verified facts or approved claims "
                    "were used. Manual review recommended."
                ),
            )
        )

    # 5. Warning on duplicate opening hooks within a generation run
    if duplicate_hook:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="duplicate_opening_hook",
                field="opening_hook",
                message="Opening hook closely duplicates another variation in this run.",
            )
        )

    # 6. Warning if prompt injection signals were detected in merchant inputs
    if prompt_injection_flags:
        issues.append(
            ValidationIssue(
                severity="warning",
                code="prompt_injection_signal",
                field="brief_inputs",
                message=(
                    "Suspicious instruction-like text was detected in source inputs and treated "
                    "strictly as untrusted data."
                ),
                matched_text=", ".join(prompt_injection_flags[:4]),
            )
        )

    has_error = any(issue.severity == "error" for issue in issues)
    has_warning = any(issue.severity == "warning" for issue in issues)
    if has_error:
        status = VariationValidationStatus.BLOCKED
    elif has_warning:
        status = VariationValidationStatus.WARNINGS
    else:
        status = VariationValidationStatus.PASSED

    return VariationValidationResult(status=status, issues=issues)


def validate_generation_batch(
    variations: list[GeneratedVariationItem],
    *,
    verified_facts: list[str],
    approved_claims: list[str],
    prohibited_claims: list[str],
    prompt_injection_flags: list[str] | None = None,
) -> tuple[list[VariationValidationResult], dict[str, Any]]:
    """Validate all variations in a run and produce an aggregate audit summary."""
    seen_hooks: set[str] = set()
    results: list[VariationValidationResult] = []

    for variation in variations:
        norm_hook = _normalize(variation.opening_hook)
        is_dup = bool(norm_hook and norm_hook in seen_hooks)
        seen_hooks.add(norm_hook)
        results.append(
            validate_variation(
                variation,
                verified_facts=verified_facts,
                approved_claims=approved_claims,
                prohibited_claims=prohibited_claims,
                prompt_injection_flags=prompt_injection_flags,
                duplicate_hook=is_dup,
            )
        )

    passed_count = sum(1 for r in results if r.status == VariationValidationStatus.PASSED)
    warning_count = sum(1 for r in results if r.status == VariationValidationStatus.WARNINGS)
    blocked_count = sum(1 for r in results if r.status == VariationValidationStatus.BLOCKED)
    total_errors = sum(
        1 for r in results for issue in r.issues if issue.severity == "error"
    )
    total_warnings = sum(
        1 for r in results for issue in r.issues if issue.severity == "warning"
    )

    summary: dict[str, Any] = {
        "total_variations": len(results),
        "passed_count": passed_count,
        "warning_count": warning_count,
        "blocked_count": blocked_count,
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "prompt_injection_flags": prompt_injection_flags or [],
    }
    return results, summary


def has_grounding_evidence(verified_facts: list[str], approved_claims: list[str]) -> bool:
    return _has_sufficient_evidence(verified_facts, approved_claims)
