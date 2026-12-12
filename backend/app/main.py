"""FastAPI application factory for AGRI INTELLIGENCE.

Run locally:  uvicorn app.main:app --reload --port 8000
Docs:         http://localhost:8000/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import API_PREFIX, APP_NAME, APP_VERSION, Settings, get_settings
from app.core.errors import CatchAllMiddleware, SafeJSONResponse, register_exception_handlers
from app.core.logging import configure_logging
from app.schemas.common import ErrorResponse

DESCRIPTION = """
Agricultural supply-demand mismatch and price-volatility prediction engine
(HackIgnite 1.0 · PS02).

**Data-integrity contract:** every response distinguishes *observed* historical
records from *forecast* (modelled) and *simulated* (what-if) values. Synthetic
demonstration data is always labelled as such.

Units: prices in **₹ per quintal**, quantities in **quintals**.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        from sqlalchemy.orm import sessionmaker

        from app.db.session import get_engine
        from app.services.market import crop_master, sync

        factory = sessionmaker(bind=get_engine(settings), expire_on_commit=False)
        try:
            with factory() as db:
                crop_master.ensure_seeded(db)
                crop_master.rematch_unmatched(db)
        except Exception:  # the database may be unreachable; /health reports it
            logging.getLogger(__name__).exception("Crop master seeding failed")
        sync.start_scheduler(settings, factory)
        yield
        sync.stop_scheduler()

    app = FastAPI(
        lifespan=lifespan,
        title=APP_NAME,
        version=APP_VERSION,
        description=DESCRIPTION,
        responses={500: {"model": ErrorResponse, "description": "Unexpected server error"}},
        default_response_class=SafeJSONResponse,
    )
    # Order matters: the last middleware added is the outermost, so CORS wraps the catch-all
    # and error responses still carry the CORS headers.
    app.add_middleware(CatchAllMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix=API_PREFIX)

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {
            "service": APP_NAME,
            "version": APP_VERSION,
            "docs": "/docs",
            "health": f"{API_PREFIX}/health",
        }

    return app


app = create_app()
