"""Creative brief CRUD, concurrency-safe Starter quota, and Gemini generation orchestration."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException, ConflictError, NotFoundError, QuotaExceededError
from app.modules.ai.claim_validator import has_grounding_evidence, validate_generation_batch
from app.modules.ai.models import (
    AdVariation,
    AIGenerationRun,
    BriefStatus,
    CreativeBrief,
    GenerationRunStatus,
    VariationValidationStatus,
)
from app.modules.ai.prompting import PROMPT_VERSION, detect_prompt_injection_signals
from app.modules.ai.provider import (
    CreativeAIProvider,
    DeterministicMockCreativeProvider,
    GeminiCreativeAdapter,
    get_creative_ai_provider,
)
from app.modules.ai.schemas import (
    AdVariationResponse,
    AIGenerationRunResponse,
    BriefQuotaResponse,
    CaptionSegment,
    CreativeBriefCreateRequest,
    CreativeBriefResponse,
    CreativeBriefUpdateRequest,
    GenerateVariationsResultResponse,
    GroundedVariationRequest,
    ValidationIssue,
)
from app.modules.assets.models import MediaAsset
from app.modules.billing.service import BillingService
from app.modules.brands.models import Brand
from app.modules.brands.service import BrandService
from app.modules.products.models import Product
from app.modules.products.service import ProductService
from app.modules.users.models import User
from app.modules.workspaces.models import Workspace

__all__ = [
    "CreativeAIProvider",
    "GeminiCreativeAdapter",
    "DeterministicMockCreativeProvider",
    "get_creative_ai_provider",
    "CreativeBriefService",
    "get_current_billing_month",
    "get_workspace_monthly_brief_limit",
]


def get_current_billing_month() -> str:
    return datetime.now(UTC).strftime("%Y-%m")


def get_workspace_monthly_brief_limit(plan_code: str) -> int | None:
    """Read authoritative monthly brief allowance from BillingService plan catalog."""
    catalog = BillingService.get_plan_catalog()
    for plan in catalog.plans:
        if plan.code == plan_code:
            return plan.monthly_creative_briefs
    return None


def _format_verified_facts(product: Product) -> list[str]:
    formatted: list[str] = []
    for fact in product.verified_facts or []:
        if isinstance(fact, dict):
            label = str(fact.get("label", "")).strip()
            value = str(fact.get("value", "")).strip()
            if label and value:
                formatted.append(f"{label}: {value}")
            elif value:
                formatted.append(value)
        elif isinstance(fact, str) and fact.strip():
            formatted.append(fact.strip())
    return formatted


def _combine_prohibited_claims(brand: Brand, product: Product) -> list[str]:
    seen: set[str] = set()
    combined: list[str] = []
    for raw in [*(brand.prohibited_claims or []), *(product.prohibited_claims or [])]:
        item = str(raw).strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            combined.append(item)
    return combined


def _serialize_variation(var: AdVariation) -> AdVariationResponse:
    return AdVariationResponse(
        id=var.id,
        workspace_id=var.workspace_id,
        brief_id=var.brief_id,
        generation_run_id=var.generation_run_id,
        variation_index=var.variation_index,
        opening_hook=var.opening_hook,
        caption_sequence=[
            CaptionSegment.model_validate(seg) for seg in (var.caption_sequence or [])
        ],
        cta=var.cta,
        creative_angle=var.creative_angle,
        rationale=var.rationale,
        claims_used=list(var.claims_used or []),
        validation_status=VariationValidationStatus(var.validation_status),
        validation_issues=[
            ValidationIssue.model_validate(issue) for issue in (var.validation_issues or [])
        ],
        is_active=var.is_active,
        created_at=var.created_at,
        updated_at=var.updated_at,
    )


def _serialize_run(
    run: AIGenerationRun, *, include_variations: bool = True
) -> AIGenerationRunResponse:
    return AIGenerationRunResponse(
        id=run.id,
        workspace_id=run.workspace_id,
        brief_id=run.brief_id,
        triggered_by_user_id=run.triggered_by_user_id,
        run_number=run.run_number,
        provider=run.provider,
        model=run.model,
        prompt_version=run.prompt_version,
        status=GenerationRunStatus(run.status),
        prompt_injection_flags=list(run.prompt_injection_flags or []),
        validation_summary=run.validation_summary,
        insufficient_evidence=run.insufficient_evidence,
        error_code=run.error_code,
        error_message=run.error_message,
        token_usage=run.token_usage,
        latency_ms=run.latency_ms,
        created_at=run.created_at,
        variations=[_serialize_variation(v) for v in (run.variations or [])]
        if include_variations
        else [],
    )


def _serialize_brief(
    db: Session, brief: CreativeBrief, *, include_variations: bool = True
) -> CreativeBriefResponse:
    run_count = (
        db.execute(
            select(func.count(AIGenerationRun.id)).where(
                AIGenerationRun.workspace_id == brief.workspace_id,
                AIGenerationRun.brief_id == brief.id,
            )
        ).scalar_one()
        or 0
    )
    active_vars: list[AdVariationResponse] = []
    if include_variations:
        rows = (
            db.execute(
                select(AdVariation)
                .where(
                    AdVariation.workspace_id == brief.workspace_id,
                    AdVariation.brief_id == brief.id,
                    AdVariation.is_active.is_(True),
                )
                .order_by(AdVariation.variation_index.asc())
            )
            .scalars()
            .all()
        )
        active_vars = [_serialize_variation(v) for v in rows]

    brand = brief.brand
    product = brief.product
    verified_facts = _format_verified_facts(product) if product else []
    approved_claims = list(product.approved_claims or []) if product else []
    prohibited_claims = _combine_prohibited_claims(brand, product) if brand and product else []

    return CreativeBriefResponse(
        id=brief.id,
        workspace_id=brief.workspace_id,
        brand_id=brief.brand_id,
        brand_name=brand.name if brand else None,
        product_id=brief.product_id,
        product_name=product.name if product else None,
        product_sku=product.sku if product else None,
        source_demo_asset_id=brief.source_demo_asset_id,
        created_by_user_id=brief.created_by_user_id,
        title=brief.title,
        campaign_objective=brief.campaign_objective,
        target_audience=brief.target_audience,
        platform=brief.platform,
        tone=brief.tone,
        creative_angle=brief.creative_angle,
        instructions=brief.instructions,
        status=BriefStatus(brief.status),
        billing_period_month=brief.billing_period_month,
        verified_fact_count=len(verified_facts),
        approved_claim_count=len(approved_claims),
        prohibited_claim_count=len(prohibited_claims),
        run_count=int(run_count),
        active_variations=active_vars,
        created_at=brief.created_at,
        updated_at=brief.updated_at,
    )


class CreativeBriefService:
    """Manages creative briefs, monthly quota locking, generation runs, and validation."""

    @staticmethod
    def get_quota(db: Session, *, workspace: Workspace) -> BriefQuotaResponse:
        month = get_current_billing_month()
        used = (
            db.execute(
                select(func.count(CreativeBrief.id)).where(
                    CreativeBrief.workspace_id == workspace.id,
                    CreativeBrief.billing_period_month == month,
                )
            ).scalar_one()
            or 0
        )
        limit = get_workspace_monthly_brief_limit(workspace.plan)
        remaining = max(0, limit - int(used)) if limit is not None else None
        return BriefQuotaResponse(
            plan=workspace.plan,
            billing_period_month=month,
            used=int(used),
            limit=limit,
            remaining=remaining,
        )

    @staticmethod
    def get_brief_or_404(db: Session, *, workspace_id: UUID, brief_id: UUID) -> CreativeBrief:
        brief = db.execute(
            select(CreativeBrief)
            .options(joinedload(CreativeBrief.brand), joinedload(CreativeBrief.product))
            .where(CreativeBrief.id == brief_id, CreativeBrief.workspace_id == workspace_id)
        ).scalar_one_or_none()
        if brief is None:
            raise NotFoundError("Creative brief not found.")
        return brief

    @staticmethod
    def _validate_source_asset(
        db: Session,
        *,
        workspace_id: UUID,
        brand_id: UUID,
        asset_id: UUID | None,
    ) -> None:
        if asset_id is None:
            return
        asset = db.execute(
            select(MediaAsset).where(
                MediaAsset.id == asset_id,
                MediaAsset.workspace_id == workspace_id,
                MediaAsset.brand_id == brand_id,
            )
        ).scalar_one_or_none()
        if asset is None:
            raise NotFoundError("Source demo asset not found in this brand.")

    @staticmethod
    def create_brief(
        db: Session,
        *,
        workspace: Workspace,
        user: User,
        payload: CreativeBriefCreateRequest,
    ) -> CreativeBriefResponse:
        # Lock workspace row so concurrent POST /briefs requests serialize cleanly
        # and cannot bypass the Starter 3 briefs/month limit.
        locked_ws = db.execute(
            select(Workspace).where(Workspace.id == workspace.id).with_for_update()
        ).scalar_one()

        month = get_current_billing_month()
        limit = get_workspace_monthly_brief_limit(locked_ws.plan)
        if limit is not None:
            used = (
                db.execute(
                    select(func.count(CreativeBrief.id)).where(
                        CreativeBrief.workspace_id == locked_ws.id,
                        CreativeBrief.billing_period_month == month,
                    )
                ).scalar_one()
                or 0
            )
            if int(used) >= limit:
                raise QuotaExceededError(
                    f"The {locked_ws.plan} plan permits up to {limit} creative briefs per "
                    f"calendar month ({month}). Upgrade to Agency for additional briefs.",
                    details={
                        "plan": locked_ws.plan,
                        "billing_period_month": month,
                        "limit": limit,
                        "used": int(used),
                    },
                )

        brand = BrandService.get_brand_or_404(
            db, workspace_id=locked_ws.id, brand_id=payload.brand_id
        )
        product = ProductService.get_product_or_404(
            db, workspace_id=locked_ws.id, product_id=payload.product_id
        )
        if product.brand_id != brand.id:
            raise AppException(
                "Selected product does not belong to the selected brand.",
                error_code="brand_product_mismatch",
            )
        CreativeBriefService._validate_source_asset(
            db,
            workspace_id=locked_ws.id,
            brand_id=brand.id,
            asset_id=payload.source_demo_asset_id,
        )

        brief = CreativeBrief(
            workspace_id=locked_ws.id,
            brand_id=brand.id,
            product_id=product.id,
            source_demo_asset_id=payload.source_demo_asset_id,
            created_by_user_id=user.id,
            title=payload.title,
            campaign_objective=payload.campaign_objective,
            target_audience=payload.target_audience,
            platform=payload.platform.value,
            tone=payload.tone,
            creative_angle=payload.creative_angle,
            instructions=payload.instructions,
            status=BriefStatus.DRAFT.value,
            billing_period_month=month,
        )
        db.add(brief)
        db.commit()

        loaded = CreativeBriefService.get_brief_or_404(
            db, workspace_id=locked_ws.id, brief_id=brief.id
        )
        return _serialize_brief(db, loaded)

    @staticmethod
    def list_briefs(
        db: Session,
        *,
        workspace_id: UUID,
        brand_id: UUID | None = None,
        product_id: UUID | None = None,
        status: BriefStatus | None = None,
        billing_period_month: str | None = None,
    ) -> list[CreativeBriefResponse]:
        stmt = (
            select(CreativeBrief)
            .options(joinedload(CreativeBrief.brand), joinedload(CreativeBrief.product))
            .where(CreativeBrief.workspace_id == workspace_id)
        )
        if brand_id is not None:
            stmt = stmt.where(CreativeBrief.brand_id == brand_id)
        if product_id is not None:
            stmt = stmt.where(CreativeBrief.product_id == product_id)
        if status is not None:
            stmt = stmt.where(CreativeBrief.status == status.value)
        if billing_period_month:
            stmt = stmt.where(CreativeBrief.billing_period_month == billing_period_month)

        stmt = stmt.order_by(CreativeBrief.created_at.desc())
        briefs = db.execute(stmt).scalars().all()
        return [_serialize_brief(db, b, include_variations=True) for b in briefs]

    @staticmethod
    def get_brief(db: Session, *, workspace_id: UUID, brief_id: UUID) -> CreativeBriefResponse:
        brief = CreativeBriefService.get_brief_or_404(
            db, workspace_id=workspace_id, brief_id=brief_id
        )
        return _serialize_brief(db, brief)

    @staticmethod
    def update_brief(
        db: Session,
        *,
        workspace_id: UUID,
        brief_id: UUID,
        payload: CreativeBriefUpdateRequest,
    ) -> CreativeBriefResponse:
        brief = CreativeBriefService.get_brief_or_404(
            db, workspace_id=workspace_id, brief_id=brief_id
        )
        updates = payload.model_dump(exclude_unset=True)
        if "source_demo_asset_id" in updates:
            CreativeBriefService._validate_source_asset(
                db,
                workspace_id=workspace_id,
                brand_id=brief.brand_id,
                asset_id=updates["source_demo_asset_id"],
            )
        if "platform" in updates and updates["platform"] is not None:
            updates["platform"] = updates["platform"].value
        if "status" in updates and updates["status"] is not None:
            updates["status"] = updates["status"].value

        for field, value in updates.items():
            setattr(brief, field, value)

        db.add(brief)
        db.commit()
        loaded = CreativeBriefService.get_brief_or_404(
            db, workspace_id=workspace_id, brief_id=brief.id
        )
        return _serialize_brief(db, loaded)

    @staticmethod
    def delete_brief(db: Session, *, workspace_id: UUID, brief_id: UUID) -> None:
        from app.modules.analytics.models import VariationMetricSnapshot
        from app.modules.approvals.models import ApprovalItem
        from app.modules.exports.models import ExportRecord
        from app.modules.video_rendering.models import RenderJob

        brief = CreativeBriefService.get_brief_or_404(
            db, workspace_id=workspace_id, brief_id=brief_id
        )
        var_ids = list(
            db.execute(
                select(AdVariation.id).where(
                    AdVariation.workspace_id == workspace_id,
                    AdVariation.brief_id == brief.id,
                )
            )
            .scalars()
            .all()
        )
        approval_count = (
            int(
                db.execute(
                    select(func.count(ApprovalItem.id)).where(
                        ApprovalItem.workspace_id == workspace_id,
                        ApprovalItem.variation_id.in_(var_ids),
                    )
                ).scalar_one()
                or 0
            )
            if var_ids
            else 0
        )
        render_count = int(
            db.execute(
                select(func.count(RenderJob.id)).where(
                    RenderJob.workspace_id == workspace_id,
                    RenderJob.creative_brief_id == brief.id,
                )
            ).scalar_one()
            or 0
        )
        export_count = int(
            db.execute(
                select(func.count(ExportRecord.id)).where(
                    ExportRecord.workspace_id == workspace_id,
                    ExportRecord.creative_brief_id == brief.id,
                )
            ).scalar_one()
            or 0
        )
        metric_count = int(
            db.execute(
                select(func.count(VariationMetricSnapshot.id)).where(
                    VariationMetricSnapshot.workspace_id == workspace_id,
                    VariationMetricSnapshot.creative_brief_id == brief.id,
                )
            ).scalar_one()
            or 0
        )
        if any([approval_count, render_count, export_count, metric_count]):
            raise ConflictError(
                "Cannot delete a creative brief that has approval reviews, renders, exports, "
                "or analytics history attached.",
                details={
                    "approval_item_count": approval_count,
                    "render_count": render_count,
                    "export_count": export_count,
                    "metric_count": metric_count,
                },
            )
        db.delete(brief)
        db.commit()

    @staticmethod
    def list_runs(
        db: Session, *, workspace_id: UUID, brief_id: UUID
    ) -> list[AIGenerationRunResponse]:
        CreativeBriefService.get_brief_or_404(db, workspace_id=workspace_id, brief_id=brief_id)
        runs = (
            db.execute(
                select(AIGenerationRun)
                .options(joinedload(AIGenerationRun.variations))
                .where(
                    AIGenerationRun.workspace_id == workspace_id,
                    AIGenerationRun.brief_id == brief_id,
                )
                .order_by(AIGenerationRun.run_number.desc())
            )
            .unique()
            .scalars()
            .all()
        )
        return [_serialize_run(r) for r in runs]

    @staticmethod
    def list_variations(
        db: Session,
        *,
        workspace_id: UUID,
        brief_id: UUID,
        include_history: bool = False,
    ) -> list[AdVariationResponse]:
        CreativeBriefService.get_brief_or_404(db, workspace_id=workspace_id, brief_id=brief_id)
        stmt = select(AdVariation).where(
            AdVariation.workspace_id == workspace_id,
            AdVariation.brief_id == brief_id,
        )
        if not include_history:
            stmt = stmt.where(AdVariation.is_active.is_(True))
        stmt = stmt.order_by(AdVariation.created_at.desc(), AdVariation.variation_index.asc())
        rows = db.execute(stmt).scalars().all()
        return [_serialize_variation(v) for v in rows]

    @staticmethod
    async def generate_variations(
        db: Session,
        *,
        workspace_id: UUID,
        brief_id: UUID,
        user: User,
        provider: CreativeAIProvider,
    ) -> GenerateVariationsResultResponse:
        # Lock ONLY the creative_briefs row (PostgreSQL disallows FOR UPDATE on outer joins).
        locked_brief = db.execute(
            select(CreativeBrief)
            .where(CreativeBrief.id == brief_id, CreativeBrief.workspace_id == workspace_id)
            .with_for_update()
        ).scalar_one_or_none()
        if locked_brief is None:
            raise NotFoundError("Creative brief not found.")

        brief = locked_brief
        brand = BrandService.get_brand_or_404(
            db, workspace_id=workspace_id, brand_id=brief.brand_id
        )
        product = ProductService.get_product_or_404(
            db, workspace_id=workspace_id, product_id=brief.product_id
        )
        verified_facts = _format_verified_facts(product)
        approved_claims = list(product.approved_claims or [])
        prohibited_claims = _combine_prohibited_claims(brand, product)

        ai_request = GroundedVariationRequest(
            product_name=product.name,
            product_sku=product.sku,
            product_category=product.category,
            product_description=product.description,
            brand_name=brand.name,
            brand_tone=brand.tone_of_voice,
            brand_guidelines=brand.brand_guidelines,
            target_audience=brief.target_audience or brand.target_audience,
            campaign_objective=brief.campaign_objective,
            platform=brief.platform,
            tone=brief.tone or brand.tone_of_voice,
            creative_angle=brief.creative_angle,
            instructions=brief.instructions,
            verified_facts=verified_facts,
            approved_claims=approved_claims,
            prohibited_claims=prohibited_claims,
            opening_hook_count=3,
        )

        injection_flags = detect_prompt_injection_signals(ai_request)
        max_run = (
            db.execute(
                select(func.coalesce(func.max(AIGenerationRun.run_number), 0)).where(
                    AIGenerationRun.brief_id == brief.id
                )
            ).scalar_one()
            or 0
        )
        run_number = int(max_run) + 1

        grounding_snapshot = {
            "brand_name": brand.name,
            "product_name": product.name,
            "product_sku": product.sku,
            "verified_facts": verified_facts,
            "approved_claims": approved_claims,
            "prohibited_claims": prohibited_claims,
            "platform": brief.platform,
            "campaign_objective": brief.campaign_objective,
        }

        # Check evidence BEFORE calling external Gemini API — never ask AI to invent facts!
        if not has_grounding_evidence(verified_facts, approved_claims):
            run = AIGenerationRun(
                workspace_id=workspace_id,
                brief_id=brief.id,
                triggered_by_user_id=user.id,
                run_number=run_number,
                provider="guardrail",
                model="precheck",
                prompt_version=PROMPT_VERSION,
                status=GenerationRunStatus.INSUFFICIENT_EVIDENCE.value,
                grounding_snapshot=grounding_snapshot,
                prompt_injection_flags=injection_flags,
                validation_summary={
                    "insufficient_evidence": True,
                    "reason": (
                        "This product has no verified facts or approved claims yet. Add verified "
                        "product evidence before generating advertising variations."
                    ),
                },
                insufficient_evidence=True,
                error_code="insufficient_evidence",
                error_message=(
                    "Insufficient evidence: add at least one verified product fact or approved "
                    "claim on the product record before generating variations."
                ),
            )
            brief.status = BriefStatus.INSUFFICIENT_EVIDENCE.value
            db.add(run)
            db.add(brief)
            db.commit()
            db.refresh(run)
            loaded_brief = CreativeBriefService.get_brief_or_404(
                db, workspace_id=workspace_id, brief_id=brief.id
            )
            return GenerateVariationsResultResponse(
                brief=_serialize_brief(db, loaded_brief),
                run=_serialize_run(run),
                variations=[],
            )

        # Fail fast with honest 503 if provider isn't configured (do not leave broken runs)
        if not provider.is_configured():
            from app.core.exceptions import ExternalServiceUnavailableError

            raise ExternalServiceUnavailableError(
                "gemini_ai",
                "GEMINI_API_KEY is not configured on the backend server.",
            )

        run = AIGenerationRun(
            workspace_id=workspace_id,
            brief_id=brief.id,
            triggered_by_user_id=user.id,
            run_number=run_number,
            provider="pending",
            model="pending",
            prompt_version=PROMPT_VERSION,
            status=GenerationRunStatus.RUNNING.value,
            grounding_snapshot=grounding_snapshot,
            prompt_injection_flags=injection_flags,
        )
        db.add(run)
        db.flush()

        try:
            gen_result = await provider.generate_variations(ai_request)
        except AppException as exc:
            run.status = GenerationRunStatus.FAILED.value
            run.error_code = exc.error_code
            run.error_message = exc.message
            db.add(run)
            db.commit()
            raise

        run.provider = gen_result.provider
        run.model = gen_result.model
        run.prompt_version = gen_result.prompt_version
        run.token_usage = gen_result.token_usage
        run.latency_ms = gen_result.latency_ms
        run.raw_output = gen_result.raw_output

        if gen_result.payload.insufficient_evidence:
            run.status = GenerationRunStatus.INSUFFICIENT_EVIDENCE.value
            run.insufficient_evidence = True
            run.error_code = "insufficient_evidence"
            run.error_message = (
                gen_result.payload.evidence_gap_reason
                or "Insufficient verified evidence to generate honest advertising variations."
            )
            run.validation_summary = {
                "insufficient_evidence": True,
                "reason": run.error_message,
            }
            brief.status = BriefStatus.INSUFFICIENT_EVIDENCE.value
            db.add(run)
            db.add(brief)
            db.commit()
            db.refresh(run)
            loaded_brief = CreativeBriefService.get_brief_or_404(
                db, workspace_id=workspace_id, brief_id=brief.id
            )
            return GenerateVariationsResultResponse(
                brief=_serialize_brief(db, loaded_brief),
                run=_serialize_run(run),
                variations=[],
            )

        # Run independent deterministic claim & safety validation
        validation_results, summary = validate_generation_batch(
            gen_result.payload.variations,
            verified_facts=verified_facts,
            approved_claims=approved_claims,
            prohibited_claims=prohibited_claims,
            prompt_injection_flags=injection_flags,
        )

        # Archive previous active variations (keep full audit history intact)
        db.execute(
            update(AdVariation)
            .where(
                AdVariation.workspace_id == workspace_id,
                AdVariation.brief_id == brief.id,
                AdVariation.is_active.is_(True),
            )
            .values(is_active=False)
        )

        created_variations: list[AdVariation] = []
        for idx, (item, val_res) in enumerate(
            zip(gen_result.payload.variations, validation_results, strict=True),
            start=1,
        ):
            variation_row = AdVariation(
                workspace_id=workspace_id,
                brief_id=brief.id,
                generation_run_id=run.id,
                variation_index=idx,
                opening_hook=item.opening_hook,
                caption_sequence=[seg.model_dump() for seg in item.caption_sequence],
                cta=item.cta,
                creative_angle=item.creative_angle,
                rationale=item.rationale,
                claims_used=item.claims_used,
                validation_status=val_res.status.value,
                validation_issues=[issue.model_dump() for issue in val_res.issues],
                is_active=True,
            )
            db.add(variation_row)
            created_variations.append(variation_row)

        run.status = GenerationRunStatus.COMPLETED.value
        run.validation_summary = summary
        brief.status = (
            BriefStatus.NEEDS_REVIEW.value
            if summary["blocked_count"] > 0 or summary["warning_count"] > 0
            else BriefStatus.GENERATED.value
        )
        db.add(run)
        db.add(brief)
        db.commit()

        # Reload with relationships for clean serialization
        db.refresh(run)
        for v in created_variations:
            db.refresh(v)
        loaded_brief = CreativeBriefService.get_brief_or_404(
            db, workspace_id=workspace_id, brief_id=brief.id
        )
        serialized_vars = [_serialize_variation(v) for v in created_variations]
        run_response = _serialize_run(run, include_variations=False)
        run_response.variations = serialized_vars

        return GenerateVariationsResultResponse(
            brief=_serialize_brief(db, loaded_brief),
            run=run_response,
            variations=serialized_vars,
        )
