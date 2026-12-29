# app/main.py
from dotenv import load_dotenv
# Forced reload for filter fix
load_dotenv()

import os

if os.getenv("SENTRY_DSN"):
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.starlette import StarletteIntegration
    from sentry_sdk.scrubber import DEFAULT_DENYLIST, EventScrubber

    sentry_sdk.init(
        dsn=os.environ["SENTRY_DSN"],
        environment=os.getenv("ENV", "local"),
        release=os.getenv("RENDER_GIT_COMMIT"),
        auto_enabling_integrations=False,  # they import every AI library installed, about 60 MB
        integrations=[StarletteIntegration(), FastApiIntegration()],
        send_default_pii=False,
        # Chats and try-on photos stay out of error reports, and so does SERVICE_KEY.
        max_request_body_size="never",
        max_breadcrumbs=0,
        include_local_variables=False,
        event_scrubber=EventScrubber(denylist=DEFAULT_DENYLIST + ["x-service-key"]),
    )

# Week 6: Validate configuration on startup
from app.core.config_validator import validate_and_report
try:
    validate_and_report()
except RuntimeError as e:
    import sys
    import logging
    logging.error(f"Configuration error: {e}")
    # Don't exit in development - just warn
    logging.warning("Continuing anyway (development mode)")

from fastapi import FastAPI

from app.core.auth_context import FrontDoorMiddleware
from app.routes.rag import router as rag_router
from app.routes import tools as tools_routes
from app.routes.fit import router as fit_router
from app.routes.health import router as health_router
from app.routes import recs, agent, assistant
# from app.routes import streaming  -> Removed (redundant)
from app.routes import agent_stream  # Week 6: Agent with thinking progress
from app.routes import metrics  # Week 6: Metrics and monitoring
from app.routes import feedback # Week 3 Day 3: Enhanced User Profile
from app.routes import events  # Phase 3: Proactive Agent
from app.routes import vto     # ✨ New VTO router


app = FastAPI(title="Cove AI Core")

# No CORS: browsers reach the AI core through the frontend's server.
app.add_middleware(FrontDoorMiddleware)

app.include_router(tools_routes.router)
app.include_router(rag_router)
app.include_router(fit_router)
app.include_router(health_router)
app.include_router(recs.router)
app.include_router(agent.router)
app.include_router(assistant.router)
app.include_router(feedback.router, prefix="/ai") # e.g. /ai/feedback
# app.include_router(streaming.router, prefix="/ai") -> Removed (redundant)
app.include_router(agent_stream.router)  # Week 6: Agent progress streaming
app.include_router(vto.router)           # ✨ New VTO router
# Week 6: Metrics endpoints
app.include_router(metrics.router, prefix="/api", tags=["metrics"])
app.include_router(events.router)  # Phase 3: Proactive Agent

from fastapi.staticfiles import StaticFiles

# Create static dir if not exists
static_path = os.path.join(os.path.dirname(__file__), "..", "static")
os.makedirs(static_path, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=static_path), name="static")


@app.get("/healthz")
async def healthz():
    return {"ok": True}

@app.get("/health")
async def health():
    return {"ok": True}
