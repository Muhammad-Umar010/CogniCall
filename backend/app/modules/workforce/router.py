"""Tenant-scoped workforce orchestration APIs."""

from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession
from app.modules.workforce.schemas import (
    AgentCapabilityUpdateRequest,
    ExperimentCreateRequest,
    HandoffRequest,
    HandoffResponse,
    RouteRequest,
    RoutingDecisionResponse,
    RoutingRuleCreateRequest,
    RoutingRuleResponse,
    WorkforceAgentAssignRequest,
    WorkforceAgentResponse,
    WorkforceCreateRequest,
    WorkforceResponse,
    WorkforceUpdateRequest,
    WorkflowCreateRequest,
    WorkflowExecuteRequest,
    WorkflowExecutionResponse,
    WorkflowResponse,
    WorkflowUpdateRequest,
)
from app.modules.workforce.service import WorkforceService
from app.schemas.common import PaginatedResponse

router = APIRouter()


@router.post("/", response_model=WorkforceResponse, status_code=status.HTTP_201_CREATED)
async def create_workforce(data: WorkforceCreateRequest, user: CurrentUser, db: DbSession) -> WorkforceResponse:
    return await WorkforceService(db, user.tenant_id).create_workforce(data)


@router.get("/", response_model=PaginatedResponse)
async def list_workforces(
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    return await WorkforceService(db, user.tenant_id).list_workforces(page, page_size)


@router.get("/dashboard")
async def workforce_dashboard(user: CurrentUser, db: DbSession, workforce_id: UUID | None = None) -> dict:
    return await WorkforceService(db, user.tenant_id).dashboard(workforce_id)


@router.get("/{workforce_id}", response_model=WorkforceResponse)
async def get_workforce(workforce_id: UUID, user: CurrentUser, db: DbSession) -> WorkforceResponse:
    return await WorkforceService(db, user.tenant_id).get_workforce(workforce_id)


@router.put("/{workforce_id}", response_model=WorkforceResponse)
async def update_workforce(
    workforce_id: UUID, data: WorkforceUpdateRequest, user: CurrentUser, db: DbSession
) -> WorkforceResponse:
    return await WorkforceService(db, user.tenant_id).update_workforce(workforce_id, data)


@router.post("/{workforce_id}/activate", response_model=WorkforceResponse)
async def activate_workforce(workforce_id: UUID, user: CurrentUser, db: DbSession) -> WorkforceResponse:
    return await WorkforceService(db, user.tenant_id).activate(workforce_id)


@router.post("/{workforce_id}/pause", response_model=WorkforceResponse)
async def pause_workforce(workforce_id: UUID, user: CurrentUser, db: DbSession) -> WorkforceResponse:
    return await WorkforceService(db, user.tenant_id).pause(workforce_id)


@router.post("/{workforce_id}/archive", response_model=WorkforceResponse)
async def archive_workforce(workforce_id: UUID, user: CurrentUser, db: DbSession) -> WorkforceResponse:
    return await WorkforceService(db, user.tenant_id).archive(workforce_id)


@router.post("/{workforce_id}/agents", response_model=WorkforceAgentResponse, status_code=status.HTTP_201_CREATED)
async def assign_workforce_agent(
    workforce_id: UUID, data: WorkforceAgentAssignRequest, user: CurrentUser, db: DbSession
) -> WorkforceAgentResponse:
    return await WorkforceService(db, user.tenant_id).assign_agent(workforce_id, data)


@router.get("/{workforce_id}/agents", response_model=list[WorkforceAgentResponse])
async def list_workforce_agents(
    workforce_id: UUID, user: CurrentUser, db: DbSession
) -> list[WorkforceAgentResponse]:
    return await WorkforceService(db, user.tenant_id).list_agents(workforce_id)


@router.get("/{workforce_id}/network")
async def workforce_network(workforce_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).network(workforce_id)


@router.get("/{workforce_id}/analytics")
async def workforce_analytics(workforce_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).analytics(workforce_id)


@router.post("/{workforce_id}/routing-rules", response_model=RoutingRuleResponse, status_code=status.HTTP_201_CREATED)
async def create_routing_rule(
    workforce_id: UUID, data: RoutingRuleCreateRequest, user: CurrentUser, db: DbSession
) -> RoutingRuleResponse:
    return await WorkforceService(db, user.tenant_id).create_rule(workforce_id, data)


@router.get("/{workforce_id}/routing-rules", response_model=list[RoutingRuleResponse])
async def list_routing_rules(workforce_id: UUID, user: CurrentUser, db: DbSession) -> list[RoutingRuleResponse]:
    return await WorkforceService(db, user.tenant_id).list_rules(workforce_id)


@router.post("/{workforce_id}/route", response_model=RoutingDecisionResponse)
async def route_workforce_call(
    workforce_id: UUID, data: RouteRequest, user: CurrentUser, db: DbSession
) -> RoutingDecisionResponse:
    return await WorkforceService(db, user.tenant_id).route(workforce_id, data)


@router.get("/{workforce_id}/routing-decisions", response_model=list[RoutingDecisionResponse])
async def list_routing_decisions(
    workforce_id: UUID, user: CurrentUser, db: DbSession, limit: int = Query(100, ge=1, le=500)
) -> list[RoutingDecisionResponse]:
    return await WorkforceService(db, user.tenant_id).list_decisions(workforce_id, limit=limit)


@router.get("/{workforce_id}/routing-analytics")
async def routing_analytics(workforce_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).routing_analytics(workforce_id)


@router.post("/{workforce_id}/handoffs", response_model=HandoffResponse)
async def initiate_handoff(
    workforce_id: UUID, data: HandoffRequest, user: CurrentUser, db: DbSession
) -> HandoffResponse:
    return await WorkforceService(db, user.tenant_id).initiate_handoff(workforce_id, data)


@router.get("/handoffs/{handoff_id}", response_model=HandoffResponse)
async def get_handoff(handoff_id: UUID, user: CurrentUser, db: DbSession) -> HandoffResponse:
    return await WorkforceService(db, user.tenant_id).get_handoff(handoff_id)


@router.get("/calls/{call_id}/handoffs", response_model=list[HandoffResponse])
async def list_call_handoffs(call_id: UUID, user: CurrentUser, db: DbSession) -> list[HandoffResponse]:
    return await WorkforceService(db, user.tenant_id).list_handoffs(call_id)


@router.get("/calls/{call_id}/context")
async def call_customer_context(call_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).customer_context(call_id)


@router.post("/{workforce_id}/workflows", response_model=WorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    workforce_id: UUID, data: WorkflowCreateRequest, user: CurrentUser, db: DbSession
) -> WorkflowResponse:
    return await WorkforceService(db, user.tenant_id).create_workflow(workforce_id, data)


@router.get("/{workforce_id}/workflows", response_model=list[WorkflowResponse])
async def list_workflows(workforce_id: UUID, user: CurrentUser, db: DbSession) -> list[WorkflowResponse]:
    return await WorkforceService(db, user.tenant_id).list_workflows(workforce_id)


@router.put("/workflows/{workflow_id}", response_model=WorkflowResponse)
async def update_workflow(
    workflow_id: UUID, data: WorkflowUpdateRequest, user: CurrentUser, db: DbSession
) -> WorkflowResponse:
    return await WorkforceService(db, user.tenant_id).update_workflow(workflow_id, data)


@router.post("/workflows/{workflow_id}/publish", response_model=WorkflowResponse)
async def publish_workflow(workflow_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowResponse:
    return await WorkforceService(db, user.tenant_id).publish_workflow(workflow_id)


@router.post("/workflows/{workflow_id}/execute", response_model=WorkflowExecutionResponse)
async def execute_workflow(
    workflow_id: UUID, data: WorkflowExecuteRequest, user: CurrentUser, db: DbSession
) -> WorkflowExecutionResponse:
    return await WorkforceService(db, user.tenant_id).execute_workflow(workflow_id, data)


@router.post("/executions/{execution_id}/pause", response_model=WorkflowExecutionResponse)
async def pause_execution(execution_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowExecutionResponse:
    return await WorkforceService(db, user.tenant_id).pause_execution(execution_id)


@router.post("/executions/{execution_id}/resume", response_model=WorkflowExecutionResponse)
async def resume_execution(execution_id: UUID, user: CurrentUser, db: DbSession) -> WorkflowExecutionResponse:
    return await WorkforceService(db, user.tenant_id).resume_execution(execution_id)


@router.post("/{workforce_id}/optimization/recommendations")
async def generate_workforce_recommendations(workforce_id: UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    return await WorkforceService(db, user.tenant_id).generate_recommendations(workforce_id)


@router.post("/optimization/recommendations/{recommendation_id}/apply")
async def apply_workforce_recommendation(recommendation_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).apply_recommendation(recommendation_id)


@router.post("/optimization/recommendations/{recommendation_id}/rollback")
async def rollback_workforce_recommendation(recommendation_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).rollback_recommendation(recommendation_id)


@router.post("/{workforce_id}/experiments")
async def create_experiment(
    workforce_id: UUID, data: ExperimentCreateRequest, user: CurrentUser, db: DbSession
) -> dict:
    return await WorkforceService(db, user.tenant_id).create_experiment(workforce_id, data)


@router.get("/{workforce_id}/experiments")
async def list_experiments(workforce_id: UUID, user: CurrentUser, db: DbSession) -> list[dict]:
    return await WorkforceService(db, user.tenant_id).list_experiments(workforce_id)


@router.post("/experiments/{experiment_id}/start")
async def start_experiment(experiment_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).start_experiment(experiment_id)


@router.post("/experiments/{experiment_id}/stop")
async def stop_experiment(experiment_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).stop_experiment(experiment_id)


@router.post("/experiments/{experiment_id}/rollback")
async def rollback_experiment(experiment_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return await WorkforceService(db, user.tenant_id).rollback_experiment(experiment_id)
