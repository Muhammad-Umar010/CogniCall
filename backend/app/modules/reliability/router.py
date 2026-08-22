"""Tenant-scoped reliability and operations APIs."""

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.modules.reliability.schemas import (
    AgentScoreResponse,
    AgentVersionResponse,
    ApplyOptimizationRequest,
    CircuitBreakerResponse,
    KnowledgeGapResponse,
    OperationsOverviewResponse,
    OptimizationRecommendationResponse,
    ProviderHealthResponse,
    ReliabilityEventResponse,
)
from app.modules.reliability.service import ReliabilityService

router = APIRouter()


@router.get("/operations/overview", response_model=OperationsOverviewResponse)
async def operations_overview(user: CurrentUser, db: DbSession) -> dict:
    return await ReliabilityService(db, user.tenant_id).operations_overview()


@router.get("/reliability/circuits", response_model=list[CircuitBreakerResponse])
async def list_circuits(user: CurrentUser, db: DbSession) -> list:
    rows = await ReliabilityService(db, user.tenant_id).list_circuits()
    return [
        CircuitBreakerResponse(
            id=row.id,
            tenant_id=row.tenant_id,
            dependency=row.dependency,
            state=row.state,
            failure_count=row.failure_count,
            success_count=row.success_count,
            last_error=row.last_error,
            opened_at=row.opened_at,
            last_failure_at=row.last_failure_at,
            last_success_at=row.last_success_at,
            updated_at=row.updated_at,
        )
        for row in rows
    ]


@router.get("/reliability/providers", response_model=list[ProviderHealthResponse])
async def list_provider_health(user: CurrentUser, db: DbSession) -> list:
    return await ReliabilityService(db, user.tenant_id).list_provider_health()


@router.get("/reliability/events", response_model=list[ReliabilityEventResponse])
async def list_reliability_events(
    user: CurrentUser,
    db: DbSession,
    limit: int = Query(50, ge=1, le=200),
) -> list:
    rows = await ReliabilityService(db, user.tenant_id).list_events(limit=limit)
    return [
        ReliabilityEventResponse(
            id=row.id,
            event_type=row.event_type,
            call_id=row.call_id,
            payload=row.payload,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/agents/{agent_id}/versions", response_model=list[AgentVersionResponse])
async def list_agent_versions(agent_id: UUID, user: CurrentUser, db: DbSession) -> list:
    rows = await ReliabilityService(db, user.tenant_id).list_agent_versions(agent_id)
    return [
            AgentVersionResponse(
            id=row.id,
            agent_id=row.agent_id,
            version_number=row.version_number,
            config_hash=row.config_hash,
            snapshot=row.snapshot,
            published_at=row.published_at,
            status=getattr(row, "status", None),
            creation_reason=getattr(row, "creation_reason", None),
            deployed_at=getattr(row, "deployed_at", None),
            rolled_back_at=getattr(row, "rolled_back_at", None),
        )
        for row in rows
    ]


@router.get("/agents/{agent_id}/score", response_model=AgentScoreResponse)
async def agent_score(agent_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await ReliabilityService(db, user.tenant_id).score_agent(agent_id)


@router.get("/campaigns/{campaign_id}/performance")
async def campaign_performance(campaign_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await ReliabilityService(db, user.tenant_id).campaign_performance(campaign_id)


@router.get("/optimization/recommendations", response_model=list[OptimizationRecommendationResponse])
async def list_recommendations(user: CurrentUser, db: DbSession) -> list:
    rows = await ReliabilityService(db, user.tenant_id).list_recommendations()
    return rows


@router.post(
    "/optimization/recommendations/generate",
    response_model=list[OptimizationRecommendationResponse],
)
async def generate_recommendations(
    user: CurrentUser,
    db: DbSession,
    campaign_id: UUID | None = None,
) -> list:
    return await ReliabilityService(db, user.tenant_id).generate_recommendations(campaign_id)


@router.post(
    "/optimization/recommendations/{recommendation_id}/apply",
    response_model=OptimizationRecommendationResponse,
)
async def apply_recommendation(
    recommendation_id: UUID,
    user: CurrentUser,
    db: DbSession,
    body: ApplyOptimizationRequest | None = None,
) -> object:
    return await ReliabilityService(db, user.tenant_id).apply_recommendation(
        recommendation_id,
        automatic=bool(body.auto) if body else False,
    )


@router.get("/knowledge/gaps", response_model=list[KnowledgeGapResponse])
async def list_knowledge_gaps(user: CurrentUser, db: DbSession) -> list:
    return await ReliabilityService(db, user.tenant_id).list_knowledge_gaps()
