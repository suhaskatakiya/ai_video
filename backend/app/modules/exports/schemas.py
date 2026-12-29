"""Pydantic schemas for captioned MP4 exports (expanded in Phase 6)."""

from pydantic import BaseModel


class ExportQuotaSnapshot(BaseModel):
    monthly_limit: int = 12
    used_this_period: int = 0
    remaining: int = 12
