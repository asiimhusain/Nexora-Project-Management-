import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import agile, auth, dashboard, notifications, projects, tasks
from app.core.config import settings
from app.core.policy import load_policy

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_policy(settings.authorization_policy_file)

app = FastAPI(
    title="Nexora Project Workspace API",
    description="Project management with centralized policy-based authorization and team collaboration.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(agile.router)
app.include_router(dashboard.router)
app.include_router(notifications.router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled request error for %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "An unexpected server error occurred."})
