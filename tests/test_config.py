from app.core.config import settings


def test_application_name():
    assert settings.APP_NAME == "Knowlex AI"


def test_database_url():
    assert settings.DATABASE_URL == "sqlite:///./knowlex.db"


def test_debug_mode():
    assert settings.DEBUG is True