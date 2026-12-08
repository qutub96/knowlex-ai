
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.session import Base
from app.db.dependencies import get_db


@pytest.fixture
def client():
    # Create an isolated in-memory database for each test.
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def create_authenticated_user(client, email):
    """Register a user and return their authentication headers."""

    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "KnowlexTest123!",
            "full_name": "Test User",
        },
    )

    assert response.status_code == 201

    login_response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": "KnowlexTest123!",
        },
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


def test_create_workspace(client):
    headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    response = client.post(
        "/workspaces/",
        headers=headers,
        json={
            "name": "Engineering Knowledge",
            "description": "Engineering documents and resources.",
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Engineering Knowledge"
    assert response.json()["description"] == "Engineering documents and resources."
    assert response.json()["owner_id"] == 1


def test_list_workspaces(client):
    headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Workspace One"},
    )

    client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Workspace Two"},
    )

    response = client.get(
        "/workspaces/",
        headers=headers,
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_workspace(client):
    headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Research Workspace"},
    )

    workspace_id = create_response.json()["id"]

    response = client.get(
        f"/workspaces/{workspace_id}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Research Workspace"


def test_update_workspace(client):
    headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Old Workspace Name"},
    )

    workspace_id = create_response.json()["id"]

    response = client.patch(
        f"/workspaces/{workspace_id}",
        headers=headers,
        json={
            "name": "Updated Workspace Name",
            "description": "Updated description.",
        },
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Workspace Name"
    assert response.json()["description"] == "Updated description."


def test_delete_workspace(client):
    headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Workspace To Delete"},
    )

    workspace_id = create_response.json()["id"]

    delete_response = client.delete(
        f"/workspaces/{workspace_id}",
        headers=headers,
    )

    assert delete_response.status_code == 204

    get_response = client.get(
        f"/workspaces/{workspace_id}",
        headers=headers,
    )

    assert get_response.status_code == 404


def test_user_cannot_access_another_users_workspace(client):
    user1_headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    user2_headers = create_authenticated_user(
        client,
        "user2@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=user1_headers,
        json={"name": "Private Workspace"},
    )

    workspace_id = create_response.json()["id"]

    response = client.get(
        f"/workspaces/{workspace_id}",
        headers=user2_headers,
    )

    assert response.status_code == 404


def test_user_cannot_update_another_users_workspace(client):
    user1_headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    user2_headers = create_authenticated_user(
        client,
        "user2@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=user1_headers,
        json={"name": "Private Workspace"},
    )

    workspace_id = create_response.json()["id"]

    response = client.patch(
        f"/workspaces/{workspace_id}",
        headers=user2_headers,
        json={"name": "Unauthorized Update"},
    )

    assert response.status_code == 404


def test_user_cannot_delete_another_users_workspace(client):
    user1_headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    user2_headers = create_authenticated_user(
        client,
        "user2@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=user1_headers,
        json={"name": "Private Workspace"},
    )

    workspace_id = create_response.json()["id"]

    response = client.delete(
        f"/workspaces/{workspace_id}",
        headers=user2_headers,
    )

    assert response.status_code == 404

    # Confirm the original owner can still access the workspace.
    owner_response = client.get(
        f"/workspaces/{workspace_id}",
        headers=user1_headers,
    )

    assert owner_response.status_code == 200


def test_unauthenticated_user_cannot_create_workspace(client):
    response = client.post(
        "/workspaces/",
        json={"name": "Unauthorized Workspace"},
    )

    assert response.status_code == 401


def test_unauthenticated_user_cannot_list_workspaces(client):
    response = client.get("/workspaces/")

    assert response.status_code == 401


def test_empty_workspace_update_is_rejected(client):
    headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Test Workspace"},
    )

    workspace_id = create_response.json()["id"]

    response = client.patch(
        f"/workspaces/{workspace_id}",
        headers=headers,
        json={},
    )

    assert response.status_code == 400

def test_workspace_name_cannot_be_set_to_null(client):
    headers = create_authenticated_user(
        client,
        "user1@knowlex.ai",
    )

    create_response = client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Original Workspace"},
    )

    workspace_id = create_response.json()["id"]

    response = client.patch(
        f"/workspaces/{workspace_id}",
        headers=headers,
        json={"name": None},
    )

    assert response.status_code == 422

    # Confirm the original name remains unchanged.
    get_response = client.get(
        f"/workspaces/{workspace_id}",
        headers=headers,
    )

    assert get_response.status_code == 200
    assert get_response.json()["name"] == "Original Workspace"
