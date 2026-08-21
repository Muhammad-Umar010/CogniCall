"""Campaign, tool catalog, contacts, and workforce analytics routes."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.modules.campaigns.catalog import catalog_public
from app.modules.campaigns.schemas import (
    CampaignAnalyticsResponse,
    CampaignAssignmentRequest,
    CampaignAssignmentResponse,
    CampaignCallSettingsRequest,
    CampaignCallSettingsResponse,
    CampaignContactCreateRequest,
    CampaignContactResponse,
    CampaignContactUpdateRequest,
    CampaignCreateRequest,
    CampaignKnowledgeRequest,
    CampaignKnowledgeResponse,
    CampaignOutboundRequest,
    CampaignResponse,
    CampaignUpdateRequest,
    WorkforceAnalyticsResponse,
)
from app.modules.campaigns.service import CampaignService
from app.modules.calls.schemas import CallResponse
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("/tools/catalog")
async def list_tool_catalog(user: CurrentUser) -> list[dict]:
    return catalog_public()


@router.get("/analytics/workforce", response_model=WorkforceAnalyticsResponse)
async def workforce_analytics(user: CurrentUser, db: DbSession) -> WorkforceAnalyticsResponse:
    return await CampaignService(db, user.tenant_id).workforce_analytics()


@router.get("/", response_model=PaginatedResponse)
async def list_campaigns(
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    return await CampaignService(db, user.tenant_id).list_campaigns(page, page_size)


@router.post("/", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED)
async def create_campaign(
    data: CampaignCreateRequest, user: CurrentUser, db: DbSession
) -> CampaignResponse:
    return await CampaignService(db, user.tenant_id).create_campaign(data)


@router.get("/{campaign_id}", response_model=CampaignResponse)
async def get_campaign(campaign_id: UUID, user: CurrentUser, db: DbSession) -> CampaignResponse:
    return await CampaignService(db, user.tenant_id).get_campaign(campaign_id)


@router.put("/{campaign_id}", response_model=CampaignResponse)
async def update_campaign(
    campaign_id: UUID, data: CampaignUpdateRequest, user: CurrentUser, db: DbSession
) -> CampaignResponse:
    return await CampaignService(db, user.tenant_id).update_campaign(campaign_id, data)


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_campaign(campaign_id: UUID, user: CurrentUser, db: DbSession) -> None:
    await CampaignService(db, user.tenant_id).delete_campaign(campaign_id)


@router.post("/{campaign_id}/activate", response_model=CampaignResponse)
async def activate_campaign(campaign_id: UUID, user: CurrentUser, db: DbSession) -> CampaignResponse:
    return await CampaignService(db, user.tenant_id).set_status(campaign_id, "active")


@router.post("/{campaign_id}/pause", response_model=CampaignResponse)
async def pause_campaign(campaign_id: UUID, user: CurrentUser, db: DbSession) -> CampaignResponse:
    return await CampaignService(db, user.tenant_id).set_status(campaign_id, "paused")


@router.post("/{campaign_id}/archive", response_model=CampaignResponse)
async def archive_campaign(campaign_id: UUID, user: CurrentUser, db: DbSession) -> CampaignResponse:
    return await CampaignService(db, user.tenant_id).set_status(campaign_id, "archived")


@router.get("/{campaign_id}/agents", response_model=list[CampaignAssignmentResponse])
async def list_campaign_agents(
    campaign_id: UUID, user: CurrentUser, db: DbSession
) -> list[CampaignAssignmentResponse]:
    return await CampaignService(db, user.tenant_id).list_assignments(campaign_id)


@router.post(
    "/{campaign_id}/agents",
    response_model=CampaignAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def assign_campaign_agent(
    campaign_id: UUID, data: CampaignAssignmentRequest, user: CurrentUser, db: DbSession
) -> CampaignAssignmentResponse:
    return await CampaignService(db, user.tenant_id).assign_agent(campaign_id, data)


@router.delete("/{campaign_id}/agents/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def unassign_campaign_agent(
    campaign_id: UUID, agent_id: UUID, user: CurrentUser, db: DbSession
) -> None:
    await CampaignService(db, user.tenant_id).unassign_agent(campaign_id, agent_id)


@router.get("/{campaign_id}/knowledge", response_model=list[CampaignKnowledgeResponse])
async def list_campaign_knowledge(
    campaign_id: UUID, user: CurrentUser, db: DbSession
) -> list[CampaignKnowledgeResponse]:
    return await CampaignService(db, user.tenant_id).list_knowledge(campaign_id)


@router.post(
    "/{campaign_id}/knowledge",
    response_model=CampaignKnowledgeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def assign_campaign_knowledge(
    campaign_id: UUID, data: CampaignKnowledgeRequest, user: CurrentUser, db: DbSession
) -> CampaignKnowledgeResponse:
    return await CampaignService(db, user.tenant_id).assign_knowledge(campaign_id, data)


@router.delete(
    "/{campaign_id}/knowledge/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unassign_campaign_knowledge(
    campaign_id: UUID, document_id: UUID, user: CurrentUser, db: DbSession
) -> None:
    await CampaignService(db, user.tenant_id).unassign_knowledge(campaign_id, document_id)


@router.get("/{campaign_id}/call-settings", response_model=CampaignCallSettingsResponse)
async def get_call_settings(
    campaign_id: UUID, user: CurrentUser, db: DbSession
) -> CampaignCallSettingsResponse:
    return await CampaignService(db, user.tenant_id).get_call_settings(campaign_id)


@router.put("/{campaign_id}/call-settings", response_model=CampaignCallSettingsResponse)
async def update_call_settings(
    campaign_id: UUID, data: CampaignCallSettingsRequest, user: CurrentUser, db: DbSession
) -> CampaignCallSettingsResponse:
    return await CampaignService(db, user.tenant_id).update_call_settings(campaign_id, data)


@router.get("/{campaign_id}/contacts", response_model=PaginatedResponse)
async def list_contacts(
    campaign_id: UUID,
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> dict:
    return await CampaignService(db, user.tenant_id).list_contacts(campaign_id, page, page_size)


@router.post(
    "/{campaign_id}/contacts",
    response_model=CampaignContactResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_contact(
    campaign_id: UUID, data: CampaignContactCreateRequest, user: CurrentUser, db: DbSession
) -> CampaignContactResponse:
    return await CampaignService(db, user.tenant_id).create_contact(campaign_id, data)


@router.put("/{campaign_id}/contacts/{contact_id}", response_model=CampaignContactResponse)
async def update_contact(
    campaign_id: UUID,
    contact_id: UUID,
    data: CampaignContactUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> CampaignContactResponse:
    return await CampaignService(db, user.tenant_id).update_contact(campaign_id, contact_id, data)


@router.delete("/{campaign_id}/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    campaign_id: UUID, contact_id: UUID, user: CurrentUser, db: DbSession
) -> None:
    await CampaignService(db, user.tenant_id).delete_contact(campaign_id, contact_id)


@router.get("/{campaign_id}/calls", response_model=PaginatedResponse)
async def list_campaign_calls(
    campaign_id: UUID,
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    return await CampaignService(db, user.tenant_id).list_campaign_calls(campaign_id, page, page_size)


@router.post(
    "/{campaign_id}/calls/outbound",
    response_model=CallResponse,
    status_code=status.HTTP_201_CREATED,
)
async def campaign_outbound_call(
    campaign_id: UUID, data: CampaignOutboundRequest, user: CurrentUser, db: DbSession
) -> CallResponse:
    return await CampaignService(db, user.tenant_id).initiate_outbound(campaign_id, data)


@router.get("/{campaign_id}/analytics", response_model=CampaignAnalyticsResponse)
async def campaign_analytics(
    campaign_id: UUID, user: CurrentUser, db: DbSession
) -> CampaignAnalyticsResponse:
    return await CampaignService(db, user.tenant_id).campaign_analytics(campaign_id)
