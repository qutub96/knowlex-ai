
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
    # Create a separate in-memory database for each test.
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


def test_user_registration(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "test@knowlex.ai",
            "password": "KnowlexTest123!",
            "full_name": "Test User",
        },
    )

    assert response.status_code == 201
    assert response.json()["email"] == "test@knowlex.ai"
    assert "hashed_password" not in response.json()


def test_duplicate_registration(client):
    user_data = {
        "email": "test@knowlex.ai",
        "password": "KnowlexTest123!",
        "full_name": "Test User",
    }

    client.post("/auth/register", json=user_data)

    response = client.post("/auth/register", json=user_data)

    assert response.status_code == 409


def test_user_login(client):
    client.post(
        "/auth/register",
        json={
            "email": "test@knowlex.ai",
            "password": "KnowlexTest123!",
            "full_name": "Test User",
        },
    )

    response = client.post(
        "/auth/login",
        json={
            "email": "test@knowlex.ai",
            "password": "KnowlexTest123!",
        },
    )

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


def test_invalid_login(client):
    response = client.post(
        "/auth/login",
        json={
            "email": "unknown@knowlex.ai",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_protected_profile_without_token(client):
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_protected_profile_with_token(client):
    client.post(
        "/auth/register",
        json={
            "email": "test@knowlex.ai",
            "password": "KnowlexTest123!",
            "full_name": "Test User",
        },
    )

    login_response = client.post(
        "/auth/login",
        json={
            "email": "test@knowlex.ai",
            "password": "KnowlexTest123!",
        },
    )

    token = login_response.json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200
    assert response.json()["email"] == "test@knowlex.ai"
    assert response.json()["full_name"] == "Test User"
