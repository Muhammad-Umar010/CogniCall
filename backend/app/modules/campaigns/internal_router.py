"""Internal runtime and authorized tool execution for ai-services."""

from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import DbSession
from app.core.security.internal_auth import verify_internal_token
from app.modules.campaigns.schemas import InternalToolExecuteRequest, InternalToolExecuteResponse
from app.modules.campaigns.tools import ToolExecutor, build_agent_runtime

router = APIRouter()


@router.get("/agents/{agent_id}/runtime", dependencies=[Depends(verify_internal_token)])
async def internal_agent_runtime(
    agent_id: UUID,
    tenant_id: UUID,
    db: DbSession,
    campaign_id: UUID | None = None,
    call_id: UUID | None = None,
) -> dict:
    return await build_agent_runtime(
        db,
        tenant_id=tenant_id,
        agent_id=agent_id,
        campaign_id=campaign_id,
        call_id=call_id,
    )


@router.post(
    "/tools/execute",
    response_model=InternalToolExecuteResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def internal_execute_tool(
    body: InternalToolExecuteRequest,
    db: DbSession,
) -> InternalToolExecuteResponse:
    result = await ToolExecutor(db, body.tenant_id).execute(
        tool_id=body.tool_id,
        arguments=body.arguments,
        agent_id=body.agent_id,
        campaign_id=body.campaign_id,
        call_id=body.call_id,
        practice_session_id=body.practice_session_id,
        is_practice=body.is_practice,
    )
    await db.commit()
    return InternalToolExecuteResponse(**result)
