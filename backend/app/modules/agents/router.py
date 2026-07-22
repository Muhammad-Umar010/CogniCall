"""AI voice agent management."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def list_agents() -> dict[str, str]:
    return {"message": "List agents — not yet implemented"}


@router.post("/")
async def create_agent() -> dict[str, str]:
    return {"message": "Create agent — not yet implemented"}


@router.get("/{agent_id}")
async def get_agent(agent_id: str) -> dict[str, str]:
    return {"message": f"Get agent {agent_id} — not yet implemented"}


@router.put("/{agent_id}")
async def update_agent(agent_id: str) -> dict[str, str]:
    return {"message": f"Update agent {agent_id} — not yet implemented"}


@router.delete("/{agent_id}")
async def delete_agent(agent_id: str) -> dict[str, str]:
    return {"message": f"Delete agent {agent_id} — not yet implemented"}


@router.post("/{agent_id}/deploy")
async def deploy_agent(agent_id: str) -> dict[str, str]:
    return {"message": f"Deploy agent {agent_id} — not yet implemented"}
