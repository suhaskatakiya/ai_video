"""Shared response schemas for scaffolded Phase 1 modules."""

from typing import Literal

from pydantic import BaseModel, Field


class ModuleStatusResponse(BaseModel):
    """Honest status descriptor for modules whose persistence/logic ships in later phases."""

    module: str
    status: Literal["scaffolded", "active"] = "scaffolded"
    planned_phase: str
    summary: str
    capabilities: list[str] = Field(default_factory=list)
