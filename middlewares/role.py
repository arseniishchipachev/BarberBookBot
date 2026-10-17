from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User, UserRole

class RoleFilterMiddleware(BaseMiddleware):
    async def __call__(
             self,
            handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
            event: TelegramObject,
            data: dict[str, Any],
    ) -> Any:
        tg_user: TgUser | None = data.get('event_from_user')

        if not tg_user:
            return await handler(event, data)

        session: AsyncSession = data["session"]
        query = select(User.role).where(User.id == tg_user.id)
        result = await session.execute(query)
        user_role = result.scalar_one_or_none()

        if user_role is None:
            user_role = UserRole.CLIENT

        data["user_role"] = user_role
        return await handler(event, data)
