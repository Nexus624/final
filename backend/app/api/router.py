"""Aggregates all versioned API routers."""

from fastapi import APIRouter

from app.api.routes import analytics, assistant, datasets, health, market, reports, sources

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(datasets.router)
api_router.include_router(analytics.router)
api_router.include_router(reports.router)
api_router.include_router(market.router)
api_router.include_router(sources.router)
api_router.include_router(assistant.router)
