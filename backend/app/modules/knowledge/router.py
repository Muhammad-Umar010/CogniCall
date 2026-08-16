"""Internal knowledge API for service-to-service retrieval."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status
from uuid import UUID

from app.api.deps import DbSession
from app.core.config.settings import settings
from app.modules.knowledge.schemas import (
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    KnowledgeSearchResult,
)
from app.modules.knowledge.service import KnowledgeService

router = APIRouter()


async def verify_internal_token(
    x_internal_token: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.INTERNAL_API_KEY:
        return
    if not x_internal_token or x_internal_token != settings.INTERNAL_API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")


@router.post(
    "/knowledge/search",
    response_model=KnowledgeSearchResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def internal_knowledge_search(
    request: KnowledgeSearchRequest,
    db: DbSession,
) -> KnowledgeSearchResponse:
    service = KnowledgeService(db, request.tenant_id)
    result = await service.search(
        request.query,
        top_k=request.top_k,
        document_ids=request.document_ids,
    )
    return KnowledgeSearchResponse(
        query=result["query"],
        results=[KnowledgeSearchResult(**item) for item in result["results"]],
        message=result.get("message"),
    )


@router.get(
    "/agents/{agent_id}/verify",
    dependencies=[Depends(verify_internal_token)],
)
async def internal_verify_agent(
    agent_id: UUID,
    tenant_id: UUID,
    db: DbSession,
) -> dict:
    """Verify agent belongs to tenant (ai-services voice sessions)."""
    from app.repositories.agent import AgentRepository

    repo = AgentRepository(db, tenant_id)
    agent = await repo.get_by_id(agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return {
        "agent_id": str(agent.id),
        "tenant_id": str(agent.tenant_id),
        "name": agent.name,
        "voice_id": agent.voice_id,
        "system_prompt": agent.system_prompt or "",
        "phone_number": agent.phone_number,
        "is_active": agent.is_active,
        "status": agent.status,
    }
