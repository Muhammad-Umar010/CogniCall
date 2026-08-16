"""AI voice agent management."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.modules.agents.schemas import AgentCreateRequest, AgentDeployRequest, AgentResponse, AgentUpdateRequest
from app.modules.agents.service import AgentService
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.get("/", response_model=PaginatedResponse)
async def list_agents(
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    return await AgentService(db, user.tenant_id).list_agents(page, page_size)


@router.post("/", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def create_agent(data: AgentCreateRequest, user: CurrentUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).create_agent(data)


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(agent_id: UUID, user: CurrentUser, db: DbSession) -> AgentResponse:
    return await AgentService(db, user.tenant_id).get_agent(agent_id)


@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: UUID, data: AgentUpdateRequest, user: CurrentUser, db: DbSession
) -> AgentResponse:
    return await AgentService(db, user.tenant_id).update_agent(agent_id, data)


@router.delete("/{agent_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agent(agent_id: UUID, user: CurrentUser, db: DbSession) -> None:
    await AgentService(db, user.tenant_id).delete_agent(agent_id)


@router.post("/{agent_id}/deploy")
async def deploy_agent(
    agent_id: UUID,
    user: CurrentUser,
    db: DbSession,
    data: AgentDeployRequest | None = None,
) -> dict:
    return await AgentService(db, user.tenant_id).deploy_agent(agent_id, data)
