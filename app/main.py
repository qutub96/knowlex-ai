from fastapi import FastAPI

app = FastAPI(
    title="Knowlex AI",
    description="Enterprise Knowledge Intelligence Platform",
    version="0.1.0",
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Knowlex AI",
        "status": "running",
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}