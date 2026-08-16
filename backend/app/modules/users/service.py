"""User service layer."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.handlers import ConflictError
from app.models import User
from app.modules.users.schemas import UserResponse, UserUpdateRequest
from app.repositories.user import UserRepository


class UserService:
    """User account management."""

    def __init__(self, db: AsyncSession, user: User) -> None:
        self._db = db
        self._user = user
        self._repo = UserRepository(db, user.tenant_id)

    def _to_response(self, user: User) -> UserResponse:
        return UserResponse.model_validate(user)

    async def get_current_user(self) -> UserResponse:
        return self._to_response(self._user)

    async def update_user(self, data: UserUpdateRequest) -> UserResponse:
        if data.email and data.email.lower() != self._user.email:
            global_repo = UserRepository(self._db, self._user.tenant_id)
            existing = await global_repo.get_by_email(data.email.lower())
            if existing and existing.id != self._user.id:
                raise ConflictError("Email already in use")
            self._user.email = data.email.lower()
        if data.full_name is not None:
            self._user.full_name = data.full_name
        await self._db.flush()
        await self._db.refresh(self._user)
        return self._to_response(self._user)

    async def delete_user(self) -> None:
        self._user.is_active = False
        await self._db.flush()
