"""Analytics module — call metrics and reporting."""

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbSession
from app.modules.analytics.schemas import (
    AgentAnalyticsResponse,
    AnalyticsOverviewResponse,
    CallAnalyticsResponse,
    IntelligenceAnalyticsResponse,
)
from app.modules.analytics.service import AnalyticsService

router = APIRouter()


@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def analytics_overview(user: CurrentUser, db: DbSession) -> AnalyticsOverviewResponse:
    return await AnalyticsService(db, user.tenant_id).get_overview()


@router.get("/calls", response_model=CallAnalyticsResponse)
async def call_analytics(
    user: CurrentUser, db: DbSession, period: str = Query("7d")
) -> CallAnalyticsResponse:
    return await AnalyticsService(db, user.tenant_id).get_call_analytics(period)


@router.get("/agents", response_model=list[AgentAnalyticsResponse])
async def agent_analytics(user: CurrentUser, db: DbSession) -> list[AgentAnalyticsResponse]:
    return await AnalyticsService(db, user.tenant_id).get_agent_analytics()


@router.get("/intelligence", response_model=IntelligenceAnalyticsResponse)
async def intelligence_analytics(
    user: CurrentUser, db: DbSession, period: str = Query("30d")
) -> IntelligenceAnalyticsResponse:
    return await AnalyticsService(db, user.tenant_id).get_intelligence_analytics(period)


@router.get("/workforce")
async def workforce_analytics(user: CurrentUser, db: DbSession) -> dict:
    from app.modules.campaigns.service import CampaignService

    return (await CampaignService(db, user.tenant_id).workforce_analytics()).model_dump()


@router.get("/export")
async def export_analytics(
    user: CurrentUser,
    db: DbSession,
    format: str = Query("csv"),
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
) -> dict:
    from app.modules.analytics.schemas import AnalyticsExportRequest

    request = AnalyticsExportRequest(format=format, start_date=start_date, end_date=end_date)
    return await AnalyticsService(db, user.tenant_id).export_analytics(request)
