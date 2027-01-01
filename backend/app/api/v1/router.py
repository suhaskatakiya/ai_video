"""Aggregated API v1 router combining health and all modular domain routers."""

from fastapi import APIRouter

from app.api.v1.endpoints.health import router as health_router
from app.modules.ai.router import router as ai_router
from app.modules.analytics.router import router as analytics_router
from app.modules.approvals.router import router as approvals_router
from app.modules.assets.router import router as assets_router
from app.modules.auth.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.brands.router import router as brands_router
from app.modules.exports.router import router as exports_router
from app.modules.pilot.router import router as pilot_router
from app.modules.products.router import router as products_router
from app.modules.users.router import router as users_router
from app.modules.video_rendering.router import renders_router
from app.modules.video_rendering.router import router as video_rendering_router
from app.modules.workspaces.router import router as workspaces_router

api_v1_router = APIRouter()

api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(workspaces_router)
api_v1_router.include_router(brands_router)
api_v1_router.include_router(products_router)
api_v1_router.include_router(assets_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(video_rendering_router)
api_v1_router.include_router(renders_router)
api_v1_router.include_router(approvals_router)
api_v1_router.include_router(exports_router)
api_v1_router.include_router(analytics_router)
api_v1_router.include_router(billing_router)
api_v1_router.include_router(pilot_router)
