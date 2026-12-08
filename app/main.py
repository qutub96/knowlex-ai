from fastapi import FastAPI

from app.core.config import settings
from app.api.routes.auth import router as auth_router
from app.api.routes.workspaces import router as workspaces_router


app = FastAPI(
    title=settings.APP_NAME,
    description="Enterprise Knowledge Intelligence Platform",
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
)


app.include_router(auth_router)
app.include_router(workspaces_router)


@app.get("/")
def home():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "status": "running",
        "version": settings.APP_VERSION,
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
    }