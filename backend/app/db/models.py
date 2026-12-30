"""Central ORM model registry imported by Alembic so autogenerate discovers every table."""

from app.db.base import Base
from app.modules.ai.models import AdVariation, AIGenerationRun, CreativeBrief
from app.modules.approvals.models import (
    ApprovalHistoryEvent,
    ApprovalItem,
    ApprovalQueue,
    ReviewComment,
)
from app.modules.assets.models import MediaAsset
from app.modules.auth.models import RefreshToken
from app.modules.brands.models import Brand
from app.modules.products.models import Product
from app.modules.users.models import User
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
]
