"""Client management endpoints (POST/GET/PATCH /api/v1/clients)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse

from app.dependencies import get_client_service
from app.models.client import ClientCreateRequest, ClientRecord, ClientUpdateRequest
from app.models.responses import ClientCreateResponse, ClientListResponse
from app.security.authentication import verify_n8n_secret
from app.services.client_service import ClientService

router = APIRouter(prefix="/clients", tags=["clients"])

_CREATE_RESPONSES = {
    200: {
        "description": "Idempotent replay of an already-registered client",
        "model": ClientCreateResponse,
    },
    201: {"description": "Client registered", "model": ClientCreateResponse},
    401: {"description": "Missing/invalid n8n API secret"},
    422: {"description": "Request validation failed"},
    502: {"description": "Airtable integration failure"},
    503: {"description": "Airtable rate limited / unavailable"},
}


@router.post("", response_model=ClientCreateResponse, status_code=201, responses=_CREATE_RESPONSES)
async def create_client(
    payload: ClientCreateRequest,
    service: ClientService = Depends(get_client_service),
    idempotency_key: str | None = Header(
        default=None, alias="Idempotency-Key", convert_underscores=False
    ),
    _: None = Depends(verify_n8n_secret),
) -> JSONResponse:
    """Register a new client (called by the n8n Client Intake workflow)."""
    status_code, response = await service.register_client(payload, idempotency_key)
    return JSONResponse(status_code=status_code, content=response.model_dump(mode="json"))


@router.get("", response_model=ClientListResponse, dependencies=[Depends(verify_n8n_secret)])
async def list_clients(
    service: ClientService = Depends(get_client_service),
    page_size: int = Query(default=100, ge=1, le=100),
    offset: str | None = Query(default=None, description="Airtable pagination token"),
) -> ClientListResponse:
    """List clients (newest first) with Airtable pagination."""
    return await service.list_clients(page_size=page_size, offset=offset)


@router.get("/{client_id}", response_model=ClientRecord, dependencies=[Depends(verify_n8n_secret)])
async def get_client(
    client_id: str, service: ClientService = Depends(get_client_service)
) -> ClientRecord:
    """Fetch a single client by Client ID."""
    return await service.get_client(client_id)


@router.patch(
    "/{client_id}", response_model=ClientRecord, dependencies=[Depends(verify_n8n_secret)]
)
async def update_client(
    client_id: str,
    updates: ClientUpdateRequest,
    service: ClientService = Depends(get_client_service),
) -> ClientRecord:
    """Update editable client fields and statuses."""
    return await service.update_client(client_id, updates)
