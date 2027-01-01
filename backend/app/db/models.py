"""Central ORM model registry imported by Alembic so autogenerate discovers every table."""

from app.db.base import Base
from app.modules.ai.models import AdVariation, AIGenerationRun, CreativeBrief
from app.modules.analytics.models import AnalyticsImport, VariationMetricSnapshot
from app.modules.approvals.models import (
    ApprovalHistoryEvent,
    ApprovalItem,
    ApprovalQueue,
    ReviewComment,
)
from app.modules.assets.models import MediaAsset
from app.modules.auth.models import RefreshToken
from app.modules.billing.models import BillingCustomer, StripeWebhookEvent, Subscription
from app.modules.brands.models import Brand
from app.modules.exports.models import ExportRecord, UsageLedgerEntry
from app.modules.pilot.models import PilotFeedback
from app.modules.products.models import Product
from app.modules.users.models import User
from app.modules.video_rendering.models import RenderJob
from app.modules.workspaces.models import Workspace, WorkspaceMember

__all__ = [
    "Base",
    "User",
    "Workspace",
    "WorkspaceMember",
    "RefreshToken",
    "Brand",
    "Product",
    "MediaAsset",
    "CreativeBrief",
    "AIGenerationRun",
    "AdVariation",
    "ApprovalQueue",
    "ApprovalItem",
    "ReviewComment",
    "ApprovalHistoryEvent",
    "RenderJob",
    "ExportRecord",
    "UsageLedgerEntry",
    "BillingCustomer",
    "Subscription",
    "StripeWebhookEvent",
    "AnalyticsImport",
    "VariationMetricSnapshot",
    "PilotFeedback",
]
