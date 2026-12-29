"""Integration tests for multi-tenant workspaces, RBAC roles, and IDOR prevention."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models import User
from app.modules.workspaces.models import WorkspaceMember, WorkspaceRole
from tests.conftest import csrf_headers

VALID_PASSWORD = "StrongPassword!2026"


def _register_client(
    app, email: str, full_name: str, workspace_name: str
) -> tuple[TestClient, dict]:
    c = TestClient(app)
    res = c.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": VALID_PASSWORD,
            "workspace_name": workspace_name,
        },
    )
    assert res.status_code == 201
    return c, res.json()


def test_workspace_create_list_update_and_members(client: TestClient, db_session: Session) -> None:
    _ = db_session
    owner_client, data = _register_client(
        client.app, "owner@brand.com", "Olivia Owner", "Studio One"
    )
    default_ws_id = data["default_workspace"]["id"]

    # Create a second workspace
    created = owner_client.post(
        "/api/v1/workspaces",
        json={"name": "Studio Two"},
        headers=csrf_headers(owner_client),
    )
    assert created.status_code == 201
    ws2 = created.json()
    assert ws2["name"] == "Studio Two"
    assert ws2["role"] == "OWNER"

    # List returns both workspaces
    listed = owner_client.get("/api/v1/workspaces")
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    # Update workspace name (OWNER allowed)
    patched = owner_client.patch(
        f"/api/v1/workspaces/{default_ws_id}",
        json={"name": "Studio One Renamed"},
        headers=csrf_headers(owner_client),
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Studio One Renamed"

    # Members endpoint returns safe user summary
    members_res = owner_client.get(f"/api/v1/workspaces/{default_ws_id}/members")
    assert members_res.status_code == 200
    members = members_res.json()
    assert len(members) == 1
    assert members[0]["role"] == "OWNER"
    assert "password_hash" not in members[0]["user"]


def test_cross_workspace_access_prevented(client: TestClient, db_session: Session) -> None:
    _ = db_session
    client_a, data_a = _register_client(
        client.app, "tenant-a@example.com", "Alice Tenant", "Alpha Homeware"
    )
    client_b, _ = _register_client(
        client.app, "tenant-b@example.com", "Bob Tenant", "Beta Kitchen"
    )
    ws_a_id = data_a["default_workspace"]["id"]

    # Tenant B must NOT see Tenant A's workspace in list
    b_list = client_b.get("/api/v1/workspaces")
    assert b_list.status_code == 200
    assert all(ws["id"] != ws_a_id for ws in b_list.json())

    # Tenant B must be denied GET / PATCH / members on Tenant A's workspace
    assert client_b.get(f"/api/v1/workspaces/{ws_a_id}").status_code == 404
    assert (
        client_b.patch(
            f"/api/v1/workspaces/{ws_a_id}",
            json={"name": "Hacked"},
            headers=csrf_headers(client_b),
        ).status_code
        == 404
    )
    assert client_b.get(f"/api/v1/workspaces/{ws_a_id}/members").status_code == 404

    # Tenant A remains unaffected
    check_a = client_a.get(f"/api/v1/workspaces/{ws_a_id}")
    assert check_a.status_code == 200
    assert check_a.json()["name"] == "Alpha Homeware"


def test_rbac_role_enforcement(client: TestClient, db_session: Session) -> None:
    _, data_owner = _register_client(
        client.app, "rbac-owner@example.com", "Owner User", "RBAC Brand"
    )
    ws_id = UUID(data_owner["default_workspace"]["id"])

    viewer_client, viewer_data = _register_client(
        client.app, "rbac-viewer@example.com", "Viewer User", "Viewer Personal"
    )
    admin_client, admin_data = _register_client(
        client.app, "rbac-admin@example.com", "Admin User", "Admin Personal"
    )
    editor_client, editor_data = _register_client(
        client.app, "rbac-editor@example.com", "Editor User", "Editor Personal"
    )

    viewer_user = db_session.get(User, UUID(viewer_data["user"]["id"]))
    admin_user = db_session.get(User, UUID(admin_data["user"]["id"]))
    editor_user = db_session.get(User, UUID(editor_data["user"]["id"]))
    assert viewer_user and admin_user and editor_user

    db_session.add_all(
        [
            WorkspaceMember(
                workspace_id=ws_id, user_id=viewer_user.id, role=WorkspaceRole.VIEWER.value
            ),
            WorkspaceMember(
                workspace_id=ws_id, user_id=editor_user.id, role=WorkspaceRole.EDITOR.value
            ),
            WorkspaceMember(
                workspace_id=ws_id, user_id=admin_user.id, role=WorkspaceRole.ADMIN.value
            ),
        ]
    )
    db_session.commit()

    # VIEWER and EDITOR can read workspace and members, but cannot PATCH
    for member_client in (viewer_client, editor_client):
        assert member_client.get(f"/api/v1/workspaces/{ws_id}").status_code == 200
        assert member_client.get(f"/api/v1/workspaces/{ws_id}/members").status_code == 200
        denied = member_client.patch(
            f"/api/v1/workspaces/{ws_id}",
            json={"name": "Unauthorized Change"},
            headers=csrf_headers(member_client),
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "insufficient_role"

    # ADMIN can PATCH
    updated = admin_client.patch(
        f"/api/v1/workspaces/{ws_id}",
        json={"name": "Admin Updated Brand"},
        headers=csrf_headers(admin_client),
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Admin Updated Brand"

    # Confirm 4 total members recorded
    members_count = len(
        db_session.execute(
            select(WorkspaceMember).where(WorkspaceMember.workspace_id == ws_id)
        )
        .scalars()
        .all()
    )
    assert members_count == 4
