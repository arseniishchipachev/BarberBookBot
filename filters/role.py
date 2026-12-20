from collections.abc import Sequence

from aiogram.filters import Filter
from aiogram.types import TelegramObject

from database.models import UserRole


class RoleFilter(Filter):
    def __init__(self, role: UserRole | Sequence[UserRole]) -> None:
        if isinstance(role, UserRole):
            self.roles = (role,)
        else:
            self.roles = tuple(role)
    async def __call__(self, event: TelegramObject, user_role: UserRole) -> bool:
        return user_role in self.roles

class AdminFilter(RoleFilter):
    def __init__(self) -> None:
        super().__init__(UserRole.ADMIN)

class BarberFilter(RoleFilter):
    def __init__(self) -> None:
        super().__init__(UserRole.BARBER)
