from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import APP_NAME, APP_VERSION
from app.database.db import Base, engine
from app.database import models
from app.database.migrations import run_migrations
from app.api.routes import router
from app.api.memory_routes import router as memory_router
from app.api.code_artifact_routes import router as code_artifact_router
from app.api.backup_routes import router as backup_router
from app.api.audit_routes import router as audit_router
from app.api.workflow_routes import router as workflow_router
from app.api.provider_routes import router as provider_router
from app.api.provider_management_routes import router as provider_management_router


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    run_migrations()
    yield


app = FastAPI(title=APP_NAME, version=APP_VERSION, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
app.include_router(router, prefix="/api/v1", tags=["AI Agent Lab"])
app.include_router(memory_router, prefix="/api/v1", tags=["Memory"])
app.include_router(code_artifact_router, prefix="/api/v1", tags=["Code Artifacts and Execution"])
app.include_router(backup_router, prefix="/api/v1", tags=["Backups and Git"])
app.include_router(audit_router, prefix="/api/v1", tags=["Audit Log"])
app.include_router(workflow_router, prefix="/api/v1", tags=["Multi-Agent Workflows"])
app.include_router(provider_router, prefix="/api/v1", tags=["Cloud Providers"])
app.include_router(provider_management_router, prefix="/api/v1")


@app.get("/")
def root():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health_check():
    return {"status": "healthy", "database": "configured", "api_enabled": False, "local_llm_enabled": False}
