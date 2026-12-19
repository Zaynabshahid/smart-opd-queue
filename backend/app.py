"""Builds the FastAPI application."""

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.clock import Clock
from backend.config import Settings
from backend.database import Database
from backend.errors import ServiceError
from backend.hub import DisplayHub
from backend.integrations import Integrations, load_integrations
from backend.queue_service import QueueService
from backend.routers import display, doctors, planning, queue, tokens, triage

DESCRIPTION = """
Smart queue for the outpatient department of a government hospital.

A patient gets a token, the triage nurse sets the urgency, and when a doctor
presses Call next the scheduling engine picks who goes in. The waiting hall
screen listens on `/ws/display` and updates the moment a patient is called.
"""


def create_app(
    settings: Optional[Settings] = None,
    clock: Optional[Clock] = None,
    integrations: Optional[Integrations] = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    db = Database(settings.db_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        db.close()

    app = FastAPI(title="Smart OPD Queue System", description=DESCRIPTION, lifespan=lifespan)
    app.state.settings = settings
    app.state.service = QueueService(db, settings, clock)
    app.state.hub = DisplayHub()
    app.state.integrations = integrations or load_integrations()

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=settings.cors_origin_regex,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ServiceError)
    async def service_error(_: Request, err: ServiceError):
        return JSONResponse(status_code=err.status_code, content={"detail": err.message})

    @app.get("/health", tags=["status"], summary="Is the server up and what is wired in")
    def health(request: Request):
        state = request.app.state
        return {
            "status": "ok",
            "strategy": state.settings.strategy,
            "modules": state.integrations.sources,
            "display_clients": state.hub.client_count,
        }

    for module in (tokens, triage, doctors, queue, planning, display):
        app.include_router(module.router)
    return app
