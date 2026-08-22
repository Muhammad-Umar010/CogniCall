"""Tenant-scoped Phase 17 quality, optimization, version, experiment, incident, and cost APIs."""

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.modules.autonomy.schemas import (
    CallQualityResponse,
    ExperimentCreateRequest,
    IncidentResolveRequest,
    VersionDeployRequest,
)
from app.modules.autonomy.service import AutonomyService
from app.modules.reliability.schemas import OptimizationRecommendationResponse

router = APIRouter()


@router.get("/calls/{call_id}/quality-score", response_model=CallQualityResponse)
async def get_call_quality(call_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).get_call_quality(call_id)


@router.post("/calls/{call_id}/quality-score", response_model=CallQualityResponse)
async def analyze_call_quality(call_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).score_call(call_id)


@router.get("/quality/summary")
async def quality_summary(
    user: CurrentUser,
    db: DbSession,
    agent_id: UUID | None = None,
    campaign_id: UUID | None = None,
):
    return await AutonomyService(db, user.tenant_id).quality_summary(
        agent_id=agent_id, campaign_id=campaign_id
    )


@router.get("/quality/trends")
async def quality_trends(user: CurrentUser, db: DbSession, days: int = Query(14, ge=1, le=90)):
    return await AutonomyService(db, user.tenant_id).quality_trends(days=days)


@router.get("/agents/{agent_id}/performance/detail")
async def agent_performance_detail(agent_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).agent_performance_detail(agent_id)


@router.get("/campaigns/{campaign_id}/intelligence")
async def campaign_intelligence(campaign_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).campaign_intelligence(campaign_id)


@router.post("/optimization/cycle")
async def run_optimization_cycle(
    user: CurrentUser,
    db: DbSession,
    campaign_id: UUID | None = None,
    agent_id: UUID | None = None,
):
    return await AutonomyService(db, user.tenant_id).generate_cycle(
        campaign_id=campaign_id, agent_id=agent_id
    )


@router.post("/optimization/recommendations/{recommendation_id}/validate")
async def validate_recommendation(recommendation_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).validate_recommendation(recommendation_id)


@router.post(
    "/optimization/recommendations/{recommendation_id}/apply-safe",
    response_model=OptimizationRecommendationResponse,
)
async def apply_safe_recommendation(recommendation_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).apply_recommendation(
        recommendation_id, automatic=False
    )


@router.post("/optimization/recommendations/{recommendation_id}/rollback")
async def rollback_recommendation(recommendation_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).rollback_recommendation(recommendation_id)


@router.get("/agents/{agent_id}/versions/compare")
async def compare_agent_versions(
    agent_id: UUID,
    user: CurrentUser,
    db: DbSession,
    left: UUID,
    right: UUID,
):
    return await AutonomyService(db, user.tenant_id).compare_versions(agent_id, left, right)


@router.post("/agents/{agent_id}/versions/{version_id}/deploy")
async def deploy_agent_version(
    agent_id: UUID,
    version_id: UUID,
    user: CurrentUser,
    db: DbSession,
    body: VersionDeployRequest | None = None,
):
    return await AutonomyService(db, user.tenant_id).deploy_version(
        agent_id, version_id, reason=(body.reason if body else None) or "manual_deploy"
    )


@router.post("/agents/{agent_id}/versions/{version_id}/rollback")
async def rollback_agent_version(agent_id: UUID, version_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).rollback_version(
        agent_id, reason=f"manual_rollback:{version_id}"
    )


@router.get("/experiments")
async def list_experiments(user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).list_experiments()


@router.post("/experiments")
async def create_experiment(body: ExperimentCreateRequest, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).create_experiment(body)


@router.post("/experiments/{experiment_id}/start")
async def start_experiment(experiment_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).start_experiment(experiment_id)


@router.post("/experiments/{experiment_id}/stop")
async def stop_experiment(experiment_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).stop_experiment(experiment_id)


@router.get("/experiments/{experiment_id}/metrics")
async def experiment_metrics(experiment_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).experiment_metrics(experiment_id)


@router.get("/knowledge/intelligence")
async def knowledge_intelligence(user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).knowledge_intelligence()


@router.get("/incidents")
async def list_incidents(user: CurrentUser, db: DbSession, status: str | None = None):
    return await AutonomyService(db, user.tenant_id).list_incidents(status=status)


@router.get("/incidents/{incident_id}")
async def get_incident(incident_id: UUID, user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).get_incident(incident_id)


@router.post("/incidents/{incident_id}/resolve")
async def resolve_incident(
    incident_id: UUID,
    user: CurrentUser,
    db: DbSession,
    body: IncidentResolveRequest | None = None,
):
    return await AutonomyService(db, user.tenant_id).resolve_incident(
        incident_id, note=body.note if body else None
    )


@router.get("/costs/summary")
async def cost_summary(
    user: CurrentUser,
    db: DbSession,
    agent_id: UUID | None = None,
    campaign_id: UUID | None = None,
):
    return await AutonomyService(db, user.tenant_id).cost_summary(
        agent_id=agent_id, campaign_id=campaign_id
    )


@router.get("/operations/intelligence")
async def operations_intelligence(user: CurrentUser, db: DbSession):
    return await AutonomyService(db, user.tenant_id).intelligence_overview()
