"""API v1 router aggregation."""

from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.crm.router import router as crm_router
from app.modules.integrations.router import router as integrations_router
from app.modules.websocket.router import router as websocket_router
from app.modules.analytics.router import router as analytics_router
from app.modules.agents.router import router as agents_router
from app.modules.calls.router import router as calls_router
from app.modules.tenants.router import router as tenants_router
from app.modules.users.router import router as users_router
from app.modules.documents.router import router as documents_router
from app.modules.handoff.router import router as handoff_router
from app.modules.calls.internal_router import router as calls_internal_router
from app.modules.knowledge.router import router as internal_router
from app.modules.telephony.router import router as telephony_router
from app.modules.campaigns.router import router as campaigns_router
from app.modules.campaigns.practice_router import router as practice_router
from app.modules.campaigns.internal_router import router as campaigns_internal_router
from app.modules.reliability.router import router as reliability_router
from app.modules.reliability.internal_router import router as reliability_internal_router
from app.modules.autonomy.router import router as autonomy_router
from app.modules.workforce.router import router as workforce_router
from app.modules.workforce.internal_router import router as workforce_internal_router
from app.modules.execution.router import router as execution_router
from app.modules.execution.internal_router import router as execution_internal_router
from app.modules.customers.router import router as customers_router
from app.modules.customers.internal_router import router as customers_internal_router

api_v1_router = APIRouter()

api_v1_router.include_router(auth_router, prefix="/auth", tags=["Authentication"])
api_v1_router.include_router(users_router, prefix="/users", tags=["Users"])
api_v1_router.include_router(tenants_router, prefix="/tenants", tags=["Tenants"])
api_v1_router.include_router(agents_router, prefix="/agents", tags=["Agents"])
api_v1_router.include_router(calls_router, prefix="/calls", tags=["Calls"])
api_v1_router.include_router(analytics_router, prefix="/analytics", tags=["Analytics"])
api_v1_router.include_router(billing_router, prefix="/billing", tags=["Billing"])
api_v1_router.include_router(crm_router, prefix="/crm", tags=["CRM"])
api_v1_router.include_router(integrations_router, prefix="/integrations", tags=["Integrations"])
api_v1_router.include_router(documents_router, prefix="/documents", tags=["Documents"])
api_v1_router.include_router(internal_router, prefix="/internal", tags=["Internal"])
api_v1_router.include_router(calls_internal_router, prefix="/internal", tags=["Internal"])
api_v1_router.include_router(telephony_router, prefix="/telephony", tags=["Telephony"])
api_v1_router.include_router(handoff_router, prefix="/handoff", tags=["Handoff"])
api_v1_router.include_router(campaigns_router, prefix="/campaigns", tags=["Campaigns"])
api_v1_router.include_router(practice_router, prefix="/practice", tags=["Practice Lab"])
api_v1_router.include_router(campaigns_internal_router, prefix="/internal", tags=["Internal"])
api_v1_router.include_router(reliability_router, tags=["Reliability"])
api_v1_router.include_router(reliability_internal_router, prefix="/internal", tags=["Internal"])
api_v1_router.include_router(autonomy_router, tags=["Autonomy"])
api_v1_router.include_router(workforce_router, prefix="/workforce", tags=["Workforce"])
api_v1_router.include_router(workforce_internal_router, prefix="/internal", tags=["Internal"])
api_v1_router.include_router(execution_router, prefix="/operations", tags=["Autonomous Operations"])
api_v1_router.include_router(execution_internal_router, prefix="/internal", tags=["Internal"])
api_v1_router.include_router(customers_router, prefix="/customers", tags=["Customers"])
api_v1_router.include_router(customers_internal_router, prefix="/internal", tags=["Internal"])
api_v1_router.include_router(websocket_router, prefix="/ws", tags=["WebSocket"])
