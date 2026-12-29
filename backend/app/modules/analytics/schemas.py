"""Pydantic schemas for variation performance analytics (expanded in Phase 7)."""

from pydantic import BaseModel


class AnalyticsOverviewPlaceholder(BaseModel):
    data_available: bool = False
    message: str = "Connect ad metrics or import campaign results after Phase 7."
