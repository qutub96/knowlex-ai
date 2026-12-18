from app.db.models import Document
from io import BytesIO
from zipfile import ZipFile

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.session import Base
from app.db.dependencies import get_db
from app.services.storage.local import LocalStorageBackend


def create_valid_docx() -> bytes:
    buffer = BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/'
            'package/2006/content-types"></Types>',
        )

        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/'
            'wordprocessingml/2006/main"><w:body/></w:document>',
        )

    return buffer.getvalue()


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

    content = b"%PDF-1.7\nSample PDF content"

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "annual-report.pdf",
                content,
                "application/pdf",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "annual-report.pdf"
    assert data["file_type"] == "pdf"
    assert data["file_size"] == len(content)
    assert data["status"] == "uploaded"
    assert data["workspace_id"] == workspace_id

    # Internal storage key must not be exposed in the response.
    assert "storage_key" not in data

    stored_files = [
        path for path in storage.base_path.rglob("*")
        if path.is_file()
    ]

    assert len(stored_files) == 1


def test_successful_docx_upload(client):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "docx@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)
    content = create_valid_docx()

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "employee-handbook.docx",
                content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "employee-handbook.docx"
    assert data["file_type"] == "docx"
    assert data["file_size"] == len(content)
    assert data["status"] == "uploaded"
    assert data["workspace_id"] == workspace_id
    assert "storage_key" not in data

    stored_files = [
        path for path in storage.base_path.rglob("*")
        if path.is_file()
    ]

    assert len(stored_files) == 1


def test_successful_txt_upload(client):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "txt@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)
    content = "Knowlex AI text upload test.".encode("utf-8")

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "project-notes.txt",
                content,
                "text/plain",
            )
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["filename"] == "project-notes.txt"
    assert data["file_type"] == "txt"
    assert data["file_size"] == len(content)
    assert data["status"] == "uploaded"
    assert data["workspace_id"] == workspace_id
    assert "storage_key" not in data

    stored_files = [
        path for path in storage.base_path.rglob("*")
        if path.is_file()
    ]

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


def test_storage_failure_returns_500(client, monkeypatch):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "storage-failure@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)

    class FailingStorage:
        def save(self, key, content):
            raise OSError("Simulated storage failure")

    monkeypatch.setattr(
        "app.api.routes.documents.get_storage_backend",
        lambda: FailingStorage(),
    )

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "storage-test.txt",
                b"Testing storage failure.",
                "text/plain",
            )
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to store the uploaded document."
    )

    # No physical document should exist.
    assert not any(storage.base_path.rglob("*"))


def test_database_failure_removes_stored_file(client, monkeypatch):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "database-failure@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)

    def failing_commit(self):
        raise RuntimeError("Simulated database failure")

    # Patch commit only after user and workspace creation.
    monkeypatch.setattr(Session, "commit", failing_commit)

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "database-test.txt",
                b"Testing database failure.",
                "text/plain",
            )
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to save document metadata."
    )

    # The file must be removed after database failure.
    assert not any(storage.base_path.rglob("*"))


def test_refresh_failure_removes_stored_file(client, monkeypatch):
    test_client, storage = client

    headers = create_authenticated_user(
        test_client,
        "refresh-failure@knowlex.ai",
    )

    workspace_id = create_workspace(test_client, headers)

    original_refresh = Session.refresh
    original_commit = Session.commit
    commit_calls = 0

    def failing_refresh(self, instance, *args, **kwargs):
        if isinstance(instance, Document):
            raise RuntimeError("Simulated refresh failure")

        return original_refresh(self, instance, *args, **kwargs)

    def tracking_commit(self):
        nonlocal commit_calls
        commit_calls += 1
        return original_commit(self)

    # Patch only after user and workspace creation.
    monkeypatch.setattr(Session, "refresh", failing_refresh)
    monkeypatch.setattr(Session, "commit", tracking_commit)

    response = test_client.post(
        f"/workspaces/{workspace_id}/documents",
        headers=headers,
        files={
            "file": (
                "refresh-test.txt",
                b"Testing document refresh failure.",
                "text/plain",
            )
        },
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Unable to save document metadata."
    )

    # The transaction must fail before commit.
    assert commit_calls == 0

    # The physical file must be removed after rollback.
    assert not any(storage.base_path.rglob("*"))
