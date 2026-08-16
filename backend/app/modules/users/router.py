"""User management."""

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.modules.users.schemas import UserResponse, UserUpdateRequest
from app.modules.users.service import UserService

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(user: CurrentUser, db: DbSession) -> UserResponse:
    return await UserService(db, user).get_current_user()


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    data: UserUpdateRequest, user: CurrentUser, db: DbSession
) -> UserResponse:
    return await UserService(db, user).update_user(data)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_current_user(user: CurrentUser, db: DbSession) -> None:
    await UserService(db, user).delete_user()
