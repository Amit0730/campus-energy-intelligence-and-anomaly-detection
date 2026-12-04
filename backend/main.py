"""CAMPUS NEXUS — Modular FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.analytics_store import AnalyticsStore
from backend.config import get_settings
from backend.routers import (
    agent,
    analytics,
    auth,
    buildings,
    digital_twin,
    incidents,
    knowledge_graph,
    ml,
    mlops,
    optimization,
    reports,
    research,
    system,
    telemetry,
)
from backend.security import attach_request_id_and_rate_limit
from backend.seed import seed_database
from backend.ws_hub import ws_hub
from telemetry.service import telemetry_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("campus_nexus")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing CAMPUS NEXUS persistence and analytical store...")
    seed_database()
    AnalyticsStore().ensure_materialized()
    await telemetry_service.start()
    yield
    await telemetry_service.stop()
    logger.info("Shutting down CAMPUS NEXUS...")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="CAMPUS NEXUS API",
        version="1.0.0",
        description="Local-First Campus Energy Management & Autonomous Optimization System (NEXUS AI)",
        lifespan=lifespan,
    )

    cors_origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            try:
                attach_request_id_and_rate_limit(request)
            except Exception as exc:
                status_code = getattr(exc, "status_code", 429)
                detail = getattr(exc, "detail", str(exc))
                return JSONResponse(status_code=status_code, content={"detail": detail})
        return await call_next(request)

    prefix = f"/api/{settings.api_version}"
    app.include_router(auth.router, prefix=prefix)
    app.include_router(buildings.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(telemetry.router, prefix=prefix)
    app.include_router(agent.router, prefix=prefix)
    app.include_router(knowledge_graph.router, prefix=prefix)
    app.include_router(ml.router, prefix=prefix)
    app.include_router(mlops.router, prefix=prefix)
    app.include_router(incidents.router, prefix=prefix)
    app.include_router(optimization.router, prefix=prefix)
    app.include_router(digital_twin.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(research.router, prefix=prefix)
    app.include_router(system.router, prefix=prefix)

    @app.websocket("/ws/{channel}")
    async def websocket_channel(websocket: WebSocket, channel: str):
        if channel not in ("telemetry", "incidents", "agent", "optimization"):
            await websocket.close(code=1008)
            return
        await ws_hub.connect(channel, websocket)
        try:
            while True:
                msg = await websocket.receive_text()
                if msg == "ping":
                    await websocket.send_json({"channel": channel, "event_type": "pong"})
        except WebSocketDisconnect:
            await ws_hub.disconnect(channel, websocket)

    return app


app = create_app()
