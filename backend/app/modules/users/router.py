"""User management."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/me")
async def get_current_user() -> dict[str, str]:
    return {"message": "Get current user — not yet implemented"}


@router.put("/me")
async def update_current_user() -> dict[str, str]:
    return {"message": "Update current user — not yet implemented"}


@router.delete("/me")
async def delete_current_user() -> dict[str, str]:
    return {"message": "Delete current user — not yet implemented"}
