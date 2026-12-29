"""Pydantic schemas for review queues and approval decisions (expanded in Phase 5)."""

from typing import Literal

from pydantic import BaseModel

ApprovalState = Literal["pending_review", "changes_requested", "approved", "rejected"]


class ApprovalQueueSummary(BaseModel):
    id: str
    name: str
    pending_count: int = 0
