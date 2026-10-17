from aiogram import Router, F

from database.models import WeekendRequest, RequestStatus
from database.repository import BarberRepository
from filters.role import AdminFilter
from aiogram.filters import CommandStart, StateFilter
from aiogram import types
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import delete, select, func, update
from keyboards.admin_kb import main_menu_kb

admin_router = Router(name="admin")
admin_router.message.filter(AdminFilter())
admin_router.callback_query.filter(AdminFilter())

@admin_router.message(CommandStart())
async def admin_command_start(message: types.Message, state: FSMContext):
    await state.clear()

    await message.answer(
        "👋 Привет! Я BarberBook Bot — твой личный помощник для быстрой записи на стрижку и уход.\n\n"
        "Здесь ты можешь выбрать своего мастера, определиться с услугой и занять удобное время всего за пару кликов.\n\n"
        "👇 Нажми кнопку ниже, чтобы начать!",
        reply_markup=main_menu_kb
    )

@admin_router.callback_query(F.data.startswith("confirm_weekend_for_barber:"))
async def confirm_barber_request(callback: types.CallbackQuery, session: AsyncSession):
    request_id = int(callback.data.split(":")[1])
    barber_repo = BarberRepository(session)

    weekend_request = await barber_repo.approve_weekend_request(request_id)
    if weekend_request is None:
        await callback.answer("Заявка уже обработана или не найдена", show_alert=True)
        return

    await callback.message.edit_text("✅ <b>Одобрено</b>")

    barber = await barber_repo.get_barber_by_id(weekend_request.barber_id)
    await callback.bot.send_message(
        chat_id=barber.user_id,
        text=f"✅ Ваш выходной на {weekend_request.date:%d.%m.%Y} одобрен",
    )
    await callback.answer()
