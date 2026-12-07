from sqlalchemy import inspect, text

from app.db.session import Base, engine
from app.db.base import init_db
from app.db.models import User, Workspace, Document


def test_database_connection():
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        assert result.scalar() == 1


def test_database_tables_creation():
    init_db()

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    assert "users" in tables
    assert "workspaces" in tables
    assert "documents" in tables


def test_model_relationships():
    assert "workspaces" in inspect(User).relationships
    assert "owner" in inspect(Workspace).relationships
    assert "documents" in inspect(Workspace).relationships
    assert "workspace" in inspect(Document).relationships