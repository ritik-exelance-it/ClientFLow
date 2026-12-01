"""API v1 router aggregating all v1 endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import clients, webhooks

router = APIRouter()
router.include_router(clients.router)
router.include_router(webhooks.router)
