from app.db.session import Base, engine

# Register all database models.
from app.db import models  # noqa: F401


def init_db():
    Base.metadata.create_all(bind=engine)