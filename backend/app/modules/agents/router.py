"""AI voice agent management."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import AdminUser, CurrentUser, DbSession
from app.modules.agents.schemas import AgentCreateRequest, AgentDeployRequest, AgentResponse, AgentUpdateRequest
from app.modules.agents.service import AgentService
from app.modules.campaigns.catalog import catalog_public
from app.modules.campaigns.schemas import AgentPerformanceResponse, AgentToolUpdateRequest
from app.modules.campaigns.service import CampaignService
from app.modules.workforce.schemas import AgentCapabilityUpdateRequest
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("/tools/catalog")
async def list_tool_catalog(user: CurrentUser) -> list[dict]:
    return catalog_public()


@router.get("/", response_model=PaginatedResponse)
async def list_agents(
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    return await AgentService(db, user.tenant_id).list_agents(page, page_size)


@router.post("/", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(data: AgentCreateRequest, user: AdminUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).create_agent(data)


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: UUID, user: CurrentUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).get_agent(agent_id)


@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: UUID, data: AgentUpdateRequest, user: AdminUser, db: DbSession
) -> AgentResponse:
    return await AgentService(db, user.tenant_id).update_agent(agent_id, data)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(agent_id: UUID, user: AdminUser, db: DbSession) -> None:
    await AgentService(db, user.tenant_id).delete_agent(agent_id)


@router.post("/{agent_id}/deploy")
async def deploy_agent(
    agent_id: UUID,
    user: CurrentUser,
    db: DbSession,
    data: AgentDeployRequest | None = None,
) -> dict:
    return await AgentService(db, user.tenant_id).deploy_agent(agent_id, data)


@router.post("/{agent_id}/publish", response_model=AgentResponse)
async def publish_agent(agent_id: UUID, user: AdminUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).publish_agent(agent_id)


@router.post("/{agent_id}/pause", response_model=AgentResponse)
async def pause_agent(agent_id: UUID, user: CurrentUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).pause_agent(agent_id)


@router.post("/{agent_id}/activate", response_model=AgentResponse)
async def activate_agent(agent_id: UUID, user: CurrentUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).set_active(agent_id, True)


@router.post("/{agent_id}/deactivate", response_model=AgentResponse)
async def deactivate_agent(agent_id: UUID, user: CurrentUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).set_active(agent_id, False)


@router.get("/{agent_id}/capabilities")
async def get_agent_capabilities(agent_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    from app.modules.workforce.service import WorkforceService

    return await WorkforceService(db, user.tenant_id).get_agent_capabilities(agent_id)


@router.put("/{agent_id}/capabilities")
async def update_agent_capabilities(
    agent_id: UUID, data: AgentCapabilityUpdateRequest, user: CurrentUser, db: DbSession
) -> dict:
    from app.modules.workforce.service import WorkforceService

    return await WorkforceService(db, user.tenant_id).update_agent_capabilities(agent_id, data)


@router.get("/{agent_id}/performance", response_model=AgentPerformanceResponse)
async def agent_performance(
    agent_id: UUID, user: CurrentUser, db: DbSession
) -> AgentPerformanceResponse:
    return await CampaignService(db, user.tenant_id).agent_performance(agent_id)


@router.get("/{agent_id}/tools")
async def list_agent_tools(agent_id: UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    return await CampaignService(db, user.tenant_id).list_agent_tools(agent_id)


@router.put("/{agent_id}/tools/{tool_id}")
async def update_agent_tool(
    agent_id: UUID,
    tool_id: str,
    data: AgentToolUpdateRequest,
    user: CurrentUser,
    db: DbSession,
) -> dict:
    return await CampaignService(db, user.tenant_id).set_agent_tool(
        agent_id, tool_id, data.enabled, data.configuration
    )
