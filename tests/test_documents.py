
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.session import Base
from app.db.dependencies import get_db
from app.services.storage.local import LocalStorageBackend


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Create an isolated in-memory database.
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

    # Use temporary storage instead of the real documents directory.
    storage = LocalStorageBackend(tmp_path / "documents")

    monkeypatch.setattr(
        "app.api.routes.documents.get_storage_backend",
        lambda: storage,
    )

    with TestClient(app) as test_client:
        yield test_client, storage

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def create_authenticated_user(client, email):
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


def create_workspace(client, headers):
    response = client.post(
        "/workspaces/",
        headers=headers,
        json={"name": "Document Test Workspace"},
    )

    assert response.status_code == 201

    return response.json()["id"]


def test_successful_pdf_upload(client):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "upload@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "annual-report.pdf",
                b"%PDF-1.7\nSample PDF content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "annual-report.pdf"
    assert data["file_type"] == "pdf"
    assert data["file_size"] == len(
        b"%PDF-1.7\nSample PDF content"
    )
    assert data["status"] == "uploaded"
    assert data["workspace_id"] == workspace_id

    # Internal storage key must not be exposed in the response.
    assert "storage_key" not in data

    # Confirm the physical file exists.
    stored_files = list(storage.base_path.rglob("*"))
    stored_files = [path for path in stored_files if path.is_file()]

    assert len(stored_files) == 1


def test_upload_requires_authentication(client):
    test_client, _ = client

    response = test_client.post(
        "/workspaces/1/documents",
        files={
            "file": (
                "report.pdf",
                b"%PDF-1.7\nSample",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 401


def test_user_cannot_upload_to_another_users_workspace(client):
    test_client, storage = client

    user1_headers = create_authenticated_user(
        test_client,
        "owner@knowlex.ai",
    )

    user2_headers = create_authenticated_user(
        test_client,
        "other@knowlex.ai",
    )

    workspace_id = create_workspace(
        test_client,
        user1_headers,
    )

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=user2_headers,
        files={
            "file": (
                "report.pdf",
                b"%PDF-1.7\nSample",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 404

    # No file should have been stored.
    assert not any(storage.base_path.rglob("*"))


def test_reject_invalid_document(client):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "invalid@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "malicious.pdf",
                b"This is not a PDF",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert not any(storage.base_path.rglob("*"))


def test_reject_oversized_document(client):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "large@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)

    oversized_content = b"A" * (10 * 1024 * 1024 + 1)

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "large.txt",
                oversized_content,
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert not any(storage.base_path.rglob("*"))


def test_reject_unsupported_file_type(client):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "unsupported@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "program.exe",
                b"sample content",
                "application/octet-stream",
            )
        },
    )

    assert response.status_code == 400
    assert not any(storage.base_path.rglob("*"))
