from fastapi import APIRouter

from app.modules._common import ModuleStatusResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/status", response_model=ModuleStatusResponse)
async def get_users_status() -> ModuleStatusResponse:
    return ModuleStatusResponse(
        module="users",
        status="active",
        planned_phase="Phase 2",
        summary="User account model and public profile serialization integrated with auth.",
        capabilities=["user_account_model", "profile_via_auth_me"],
    )
