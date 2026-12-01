"""Phase 7 callback endpoint: POST /api/v1/webhooks/n8n/proposal-status."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.dependencies import get_client_service
from app.models.webhook import WebhookAck, WebhookPayload
from app.security.authentication import verify_webhook_secret
from app.services.client_service import ClientService

router = APIRouter(prefix="/webhooks/n8n", tags=["webhooks"])

_WEBHOOK_RESPONSES = {
    200: {"description": "Callback accepted / duplicate / ignored", "model": WebhookAck},
    401: {"description": "Missing/invalid webhook secret"},
    404: {"description": "Airtable record not found or client_id mismatch"},
    422: {"description": "Invalid callback payload"},
    502: {"description": "Airtable integration failure"},
}


@router.post("/proposal-status", response_model=WebhookAck, responses=_WEBHOOK_RESPONSES)
async def proposal_status_callback(
    payload: WebhookPayload,
    service: ClientService = Depends(get_client_service),
    _: None = Depends(verify_webhook_secret),
) -> JSONResponse:
    """Receive a Phase 7 lifecycle event and update the Airtable record."""
    status_code, ack = await service.process_webhook(payload)
    return JSONResponse(status_code=status_code, content=ack.model_dump(mode="json"))
