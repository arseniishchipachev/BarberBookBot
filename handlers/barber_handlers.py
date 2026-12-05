from aiogram import Router, F
from aiogram.types import CallbackQuery

from config import config

from database.models import Appointment, Schedule, RequestStatus, BlockReason
from services.slots import get_unavailable_slots, WORKING_HOURS, now_local
from filters.role import BarberFilter
from aiogram.filters import CommandStart, StateFilter
from aiogram import types
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import delete, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from database.repository import BarberRepository, AppointmentRepository
from database.models import AppointmentStatus
from datetime import datetime
from html import escape
from services.schedule import get_work_day
from keyboards.common import MAIN_MENU_TEXT, main_reply_kb
from handlers.states import BarberScheduledState, BarberWeekendState, BarberBlockedSlotsState
from keyboards.barber_kb import main_menu_kb, get_cancel_reasons_kb, get_barber_dates_kb, back_to_schedule_dates_kb, \
    get_schedule_day_kb, get_reason_for_weekend_kb, back_to_dates_or_schedule_kb, confirm_weekend_kb, \
    back_to_main_menu_kb, get_time_slots_for_block_kb, get_reason_for_blocked_slots_kb, final_blocked_slot_kb
from keyboards.admin_kb import admin_weekend_request_kb
import logging

logger = logging.getLogger(__name__)

barber_router = Router(name='barber')
barber_router.message.filter(BarberFilter())
barber_router.callback_query.filter(BarberFilter())

@barber_router.message(F.text == MAIN_MENU_TEXT)
async def main_menu_reply(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        text="👋 Привет, мастер! Это твоя рабочая панель управления.\n\n"
             "Здесь ты можешь быстро настроить свой сегодняшний рабочий день, закрыть время\n"
             " для спонтанных клиентов или запланировать отдых.\n\n"
             "👇 Выбери нужное действие:",
        reply_markup=main_menu_kb
    )

@barber_router.message(CommandStart())
async def barber_command_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Привет, мастер! Это твоя рабочая панель управления.\n\n"
            "Здесь ты можешь быстро настроить свой сегодняшний рабочий день, закрыть время\n"
            " для спонтанных клиентов или запланировать отдых.",
        reply_markup=main_reply_kb
    )

    await message.answer(
        "👇 <b>Выбери нужное действие:</b>",
        reply_markup=main_menu_kb
    )

@barber_router.callback_query(F.data == "main_menu")
async def main_menu(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "👋 Привет, мастер! Это твоя рабочая панель управления.\n\n"
        "Здесь ты можешь быстро настроить свой сегодняшний рабочий день, закрыть время\n"
        " для спонтанных клиентов или запланировать отдых.\n\n"
        "👇 Выбери нужное действие:", reply_markup=main_menu_kb
    )
    await callback.answer()

@barber_router.callback_query(F.data.startswith("barber_cancel:"))
async def choose_cancel_reason(callback: types.CallbackQuery, session: AsyncSession):
    booking_id = int(callback.data.split(":")[1])

    appointment: Appointment | None = await session.get(Appointment, booking_id)
    if appointment is None:
        await callback.answer("Запись уже была удалена.", show_alert=True)
        return

    await callback.message.edit_text(
        f"Укажи причину отмены записи на {appointment.appointment_date:%d.%m в %H:%M}:",
        reply_markup=get_cancel_reasons_kb(booking_id)
    )
    await callback.answer()

REASONS_MAP = {
    "illness": "Болезнь мастера",
    "schedule": "Сдвиг расписания / накладка",
    "force_majeure": "Технический сбой / форс-мажор",
}

@barber_router.callback_query(F.data.startswith("b_reason:"))
async def process_cancel_reason(callback: types.CallbackQuery, session: AsyncSession):
    _, booking_id_str, reason_code = callback.data.split(":")
    booking_id = int(booking_id_str)
    reason_text = REASONS_MAP.get(reason_code, "Форс-мажор")

    appointment: Appointment | None = await session.get(Appointment, booking_id)
    if not appointment:
        await callback.answer("Запись уже была удалена.", show_alert=True)
        return

    client_id = appointment.user_id
    booking_time = appointment.appointment_date.strftime("%d.%m.%Y в %H:%M")

    await session.delete(appointment)
    await session.flush()

    if client_id:
        try:
            await callback.bot.send_message(
                chat_id=client_id,
                text=(
                    f"⚠️ <b>Запись отменена мастером!</b>\n\n"
                    f"Время: <b>{booking_time}</b>\n"
                    f"Причина: <i>{reason_text}</i>\n\n"
                    f"Пожалуйста, выберите другое удобное время."
                )
            )
        except TelegramAPIError:
            pass

    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_by_user_id(callback.from_user.id)
    barber_name = escape(barber.name) if barber else "Мастер"

    for admin_id in config.tg_bot.admin_ids:
        try:
            await callback.bot.send_message(
                chat_id=admin_id,
                text=(
                    f"🚨 <b>{barber_name} отменил запись на {booking_time}!</b>\n\n"
                    f"🕒 Время: {booking_time}\n"
                    f"❓ Причина: {reason_text}"
                )
            )
        except TelegramAPIError:
            pass

    await callback.message.edit_text(
        f"❌ <b>Запись #{booking_id} отменена.</b>\nПричина: {reason_text}\nКлиент и админ оповещены.",
        reply_markup=back_to_main_menu_kb
    )
    await callback.answer("Запись отменена")

@barber_router.callback_query(F.data == "barber_schedule")
async def choosing_schedule_date(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BarberScheduledState.choosing_date)

    await callback.message.edit_text(
        '<b>📅 Просмотр расписания</b>\n\n'
        'Выбери интересующую тебя дату, чтобы увидеть список записей:',
        reply_markup=get_barber_dates_kb()
    )
    await callback.answer()

@barber_router.callback_query(StateFilter(BarberScheduledState.choosing_date, BarberWeekendState.choosing_date, BarberBlockedSlotsState.choosing_date), F.data.startswith("dates_page:"))
async def paginate_schedule_dates(callback: types.CallbackQuery):
    offset = int(callback.data.split(":")[1])
    await callback.message.edit_reply_markup(
        reply_markup=get_barber_dates_kb(week_offset=offset)
    )
    await callback.answer()


@barber_router.callback_query(BarberScheduledState.choosing_date, F.data.startswith("select_date:"))
async def show_schedule_for_date(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    date_str = callback.data.split(":")[1]
    selected_date = datetime.strptime(date_str, "%Y-%m-%d").date()

    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_by_user_id(callback.from_user.id)
    if not barber:
        await callback.answer("Профиль мастера не найден.", show_alert=True)
        return

    formatted_date = selected_date.strftime("%d.%m.%Y")

    work_day = await get_work_day(barber_repo, barber.id, selected_date)

    if not work_day.is_working:
        await state.clear()
        await callback.message.edit_text(
            text=f"<b>📅 Расписание на {formatted_date}</b>\n\n"
                 f"🏖 <b>У тебя в этот день выходной.</b>",
            reply_markup= back_to_schedule_dates_kb
        )
        await callback.answer()
        return

    stmt = (
        select(Appointment).options(
            selectinload(Appointment.service),
            selectinload(Appointment.user)
        )
        .where(
            Appointment.barber_id==barber.id,
            func.date(Appointment.appointment_date) == selected_date,
            Appointment.status.in_([AppointmentStatus.CONFIRMED, AppointmentStatus.BLOCKED])
        )
        .order_by(Appointment.appointment_date)
    )
    result = await session.scalars(stmt)
    appointments: list[Appointment] = list(result.all())

    work_hours = f"{work_day.start_time:%H:%M} - {work_day.end_time:%H:%M}"
    text_lines = [
        f"<b>📅 Расписание на {formatted_date}:</b>",
        f"⏰ Смена: <b>{work_hours}</b>\n"
    ]

    clients_apps = [app for app in appointments if app.status == AppointmentStatus.CONFIRMED]
    blocked_apps = [app for app in appointments if app.status == AppointmentStatus.BLOCKED]

    if not appointments:
        text_lines.append("<i>Записей клиентов на этот день пока нет.</i>")
    else:
        text_lines.append(f"Всего клиентов: <b>{len(clients_apps)}</b>\n")
        if blocked_apps:
            text_lines.append(f"🔒 Заблокировано: <b>{len(blocked_apps)}</b>\n")
        for app in appointments:
            time_str = app.appointment_date.strftime("%H:%M")
            if app.status == AppointmentStatus.BLOCKED:
                reason_text = REASON_MAP.get(app.block_reason.value,"Без причины") if app.block_reason else "Без причины"
                text_lines.append(
                    f"🔒 <b>{time_str}</b> — заблокировано\n"
                    f"   📝 {reason_text}\n"
                )
            else:
                service_title = app.service.service_name if app.service else "Услуга не указана"
                client_name = app.user.full_name if app.user else "Клиент"

                text_lines.append(
                    f"▫️ <b>{time_str}</b> — {service_title}\n"
                    f"   👤 {client_name}\n"
                )

    await state.clear()
    await callback.message.edit_text(
        text="\n".join(text_lines),
        reply_markup=get_schedule_day_kb(appointments)
    )
    await callback.answer()

@barber_router.callback_query(F.data.startswith("unblock_slot:"))
async def delete_blocked_slot(callback: types.CallbackQuery, session: AsyncSession):
    slot_id = int(callback.data.split(":")[1])
    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_by_user_id(callback.from_user.id)
    if not barber:
        await callback.answer("Профиль мастера не найден.", show_alert=True)
        return

    appointment_repo = AppointmentRepository(session)
    appointment_data = await appointment_repo.get_appointment_by_id(slot_id)
    if not appointment_data:
        await callback.answer("Блокировка уже снята", show_alert=True)
        return

    if appointment_data.barber_id != barber.id:
        await callback.answer("Это не твой слот", show_alert=True)
        return

    if appointment_data.status != AppointmentStatus.BLOCKED:
        await callback.answer("Это не блокировка", show_alert=True)
        return

    if appointment_data.appointment_date < now_local():
        await callback.answer("Это время уже прошло", show_alert=True)
        return

    slot_text = appointment_data.appointment_date.strftime("%d.%m.%Y в %H:%M")
    await appointment_repo.delete_appointment(appointment_data)
    await callback.message.edit_text(
        text=f"🔓 <b>Блокировка на {slot_text} снята.</b>\n\n"
             f" Это время снова доступно для записи",
        reply_markup=back_to_schedule_dates_kb
    )
    await callback.answer()

@barber_router.callback_query(F.data == 'barber_choose_weekend')
async def choosing_weekend(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BarberWeekendState.choosing_date)

    await callback.message.edit_text(
        text=(
            "<b>📅 Запрос выходного дня</b>\n\n"
            "Выбери дату, на которую хочешь поставить выходной.\n\n"
            "⚠️ <b>Важно:</b> Выходной можно взять только на те дни, где <b>нет активных записей</b>. "
            "Если к тебе уже записаны клиенты, сначала согласуй перенос с администратором.\n\n"
            "👇 <b>Выбери дату на календаре:</b>"
        ),  reply_markup=get_barber_dates_kb()
    )
    await callback.answer()


@barber_router.callback_query(BarberWeekendState.choosing_date, F.data.startswith("select_date:"))
async def choosing_date_for_weekend(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
        date_str = callback.data.split(":")[1]
        selected_date = datetime.strptime(date_str, "%Y-%m-%d").date()

        barber_repo = BarberRepository(session)
        barber = await barber_repo.get_by_user_id(callback.from_user.id)
        if not barber:
            await callback.answer("Профиль мастера не найден.", show_alert=True)
            return

        slots = await barber_repo.get_booking_slots(barber.id, selected_date)

        if slots:
            await callback.message.edit_text(
                text="⚠️ <b>На данное число есть запись!</b>\n\n"
                    "Обратитесь к администратору или отмените активные"
                    " записи через раздел расписание",
                reply_markup=back_to_dates_or_schedule_kb
            )
            await callback.answer()
            return

        await state.update_data(weekend_date=date_str)
        await state.set_state(BarberWeekendState.choosing_reason)

        await callback.message.edit_text(
            text=f"❓ <b>Укажи причину запроса выходного</b>\n\n"
                 f"Эта информация будет автоматически отправлена администратору "
                 f" для подтверждения твоей заявки.\n\n"
                 f"👇 Выбери подходящий пункт:",
            reply_markup=get_reason_for_weekend_kb
        )
        await callback.answer()

REASONS_MAP_FOR_WEEKEND = {
    "sick": "🤒 Плохое самочувствие / болезнь",
    "family": "🏠 Семейные обстоятельства",
    "study": "📚 Учёба",
    "personal": "☕️ Личные дела / отгул"
}

@barber_router.callback_query(BarberWeekendState.choosing_reason,F.data.startswith('weekend_reason:'))
async def choosing_reason_weekend(callback: types.CallbackQuery, state: FSMContext):
    reason_code = callback.data.split(":")[1]
    reason = REASONS_MAP_FOR_WEEKEND.get(reason_code)
    user_data = await state.get_data()
    date_for_weekend = datetime.strptime(user_data["weekend_date"], "%Y-%m-%d").date()

    await state.update_data(reason_for_weekend=reason)
    await state.set_state(BarberWeekendState.confirm_creation)

    await callback.message.edit_text(
        text=f"📊 <b>Проверь данные твоей заявки</b>\n\n"
             f"Пожалуйста, убедись, что вся информация указана верно. \n"
             f"Если нужно что-то исправить, просто нажми кнопку «❌ Отменить заявку»\n\n"
             f"Дата: {date_for_weekend:%d.%m.%Y}\n\n"
             f"Причина: {reason}",
        reply_markup=confirm_weekend_kb
        )
    await callback.answer()

@barber_router.callback_query(BarberWeekendState.confirm_creation, F.data == 'confirm_weekend')
async def confirm_creation_weekend(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_by_user_id(callback.from_user.id)
    date_for_weekend = datetime.strptime(user_data["weekend_date"], "%Y-%m-%d").date()
    reason = user_data["reason_for_weekend"]

    created_weekend = await barber_repo.create_weekend_request(
        barber_id=barber.id,
        target_date=date_for_weekend,
        reason=reason,
    )

    for admin_id in config.tg_bot.admin_ids:
        try:
            await callback.bot.send_message(
                chat_id=admin_id,
                text=f"📅 <b>Новая заявка на выходной</b>\n\n"
                     f"<b>Барбер:</b> {barber.name}\n"
                     f"<b>Дата: </b>{date_for_weekend:%d.%m.%Y}\n"
                     f"<b>Причина: </b>{reason}",
                reply_markup=admin_weekend_request_kb(weekend_request_id=created_weekend.id)
            )
        except TelegramAPIError as error:
            logger.warning("Не удалось уведомить админа %s: %s", admin_id, error)

    await callback.message.edit_text(
        text="🎉 Заявка успешно создана!\n\n"
             "Ожидай подтверждения администратором",
        reply_markup=back_to_main_menu_kb
    )

    await state.clear()
    await callback.answer()

@barber_router.callback_query(BarberWeekendState.confirm_creation, F.data == 'cancel_weekend')
async def cancel_creation_weekend(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        text='❌ <b>Заявка отменена.</b>',
        reply_markup=back_to_main_menu_kb
    )
    await state.clear()
    await callback.answer()

@barber_router.callback_query(F.data == 'barber_blocked_slot')
async def choosing_date_for_blocked_slot(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BarberBlockedSlotsState.choosing_date)
    await callback.message.edit_text(
        text='📅 Выбери дату, когда ты хочешь заблокировать слот',
        reply_markup=get_barber_dates_kb()
    )
    await callback.answer()

@barber_router.callback_query(StateFilter(BarberBlockedSlotsState.choosing_date,BarberBlockedSlotsState.choosing_reason), F.data.startswith('select_date:'))
async def choosing_slot_for_blocked(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    date_str = callback.data.split(':')[1]
    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_by_user_id(callback.from_user.id)

    if not barber:
        await callback.answer("Профиль мастера не найден.", show_alert=True)
        return

    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    work_day = await get_work_day(barber_repo, barber.id, target_date)

    if not work_day.is_working:
        await callback.answer(
            "😴 У тебя в этот день выходной! Пожалуйста, выбери другую дату.",
            show_alert=True
        )
        return

    unavailable_slots = await get_unavailable_slots(barber_repo, barber.id, target_date)

    if all(slot in unavailable_slots for slot in WORKING_HOURS):
        await callback.answer(
            "😔 На этот день свободного времени не осталось. Пожалуйста, выбери другую дату.",
            show_alert=True
        )
        return

    await state.update_data(selected_date=date_str)
    await state.set_state(BarberBlockedSlotsState.choosing_time)

    await callback.message.edit_text(
        text=f"🕒 <b>Блокировка рабочего времени</b>\n\n"
             f"Выбери тайм-слот, который нужно закрыть для онлайн-записи.\n"
             f"Ты можешь заблокировать один час.\n\n"
             f"📅 <b>Выбранная дата:</b> {target_date.strftime('%d.%m.%Y')}\n\n"
             f"👇 <b>Нажми на свободное время для блокировки:</b>",
        reply_markup=get_time_slots_for_block_kb(unavailable_slots)
    )
    await callback.answer()

@barber_router.callback_query(BarberBlockedSlotsState.choosing_time, F.data.startswith('select_time:'))
async def choosing_reason_for_blocked(callback: types.CallbackQuery, state: FSMContext):
    blocked_slot = callback.data.split(':', 1)[1]
    user_data = await state.get_data()
    target_date = datetime.strptime(user_data['selected_date'], "%Y-%m-%d").date()
    await state.update_data(selected_slot=blocked_slot)

    await state.set_state(BarberBlockedSlotsState.choosing_reason)
    await callback.message.edit_text(
        text=f'❓<b> Укажи причину блокировки времени</b>\n\n'
             f'Выбери, для чего необходимо закрыть этот тайм-слот. Информация зафиксируется в системе.\n\n'
             f'🕒 <b>Блокируемое время:</b> {blocked_slot}\n'
             f'📅 <b>Дата:</b> {target_date.strftime('%d.%m.%Y')}\n\n'
             f'👇 Выбери причину:',
        reply_markup=get_reason_for_blocked_slots_kb(user_data['selected_date'])
    )
    await callback.answer()

REASON_MAP = {
    'client':'‍🚶‍♂️ Клиент с улицы',
    'break':'☕️ Перерыв / Обед',
    'tech':'🛠 Технический блок'
}
@barber_router.callback_query(BarberBlockedSlotsState.choosing_reason, F.data.startswith('reason_for_blocked:'))
async def get_reason_for_blocked_slots(callback: types.CallbackQuery, state: FSMContext):
    reason = callback.data.split(":")[1]
    reason_str = REASON_MAP.get(reason)
    user_data = await state.get_data()
    target_date = datetime.strptime(user_data['selected_date'], "%Y-%m-%d").date()
    await state.update_data(selected_reason=reason)

    await state.set_state(BarberBlockedSlotsState.confirm_blocked_slot)
    await callback.message.edit_text(
        text=f'✨ <b>Детали блокировки:</b>\n\n'
             f"📅 <b>Дата:</b> {target_date.strftime('%d.%m.%Y')}\n"
             f"🕒 <b>Время:</b> {user_data['selected_slot']}\n"
             f'❓ <b>Причина:</b> {reason_str}\n\n'
             f'👇 Всё верно? Заблокируй слот:',
        reply_markup=final_blocked_slot_kb
    )
    await callback.answer()

@barber_router.callback_query(BarberBlockedSlotsState.confirm_blocked_slot, F.data == "confirm_blocked")
async def confirm_blocked_slot(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    reason = BlockReason(user_data["selected_reason"])

    slot_datetime = datetime.strptime(
        f"{user_data['selected_date']} {user_data['selected_slot']}",
        "%Y-%m-%d %H:%M"
    )

    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_by_user_id(callback.from_user.id)
    if barber is None:
        await callback.answer("Профиль мастера не найден.", show_alert=True)
        return

    if slot_datetime <= now_local():
        unavailable_slots = await get_unavailable_slots(barber_repo, barber.id, slot_datetime.date())
        await callback.message.edit_text(
            text="⏰ Это время уже прошло. Выбери другое:",
            reply_markup=get_time_slots_for_block_kb(unavailable_slots)
        )
        await state.set_state(BarberBlockedSlotsState.choosing_time)
        await callback.answer()
        return

    blocked_id = await barber_repo.block_slot(barber.id, slot_datetime, reason)
    if blocked_id is None:
        unavailable_slots = await get_unavailable_slots(barber_repo, barber.id, slot_datetime.date())
        await callback.message.edit_text(
            text="😔 Это время только что заняли. Выбери другое:",
            reply_markup=get_time_slots_for_block_kb(unavailable_slots)
        )
        await state.set_state(BarberBlockedSlotsState.choosing_time)
        await callback.answer()
        return

    await callback.message.edit_text(
        text="🎉 <b>Слот успешно заблокирован!</b>\n\n"
             f"📅 <b>Дата:</b> {slot_datetime:%d.%m.%Y}\n"
             f"🕒 <b>Время:</b> {slot_datetime:%H:%M}\n"
             f"❓ <b>Причина:</b> {REASON_MAP[user_data['selected_reason']]}",
        reply_markup=back_to_main_menu_kb
    )
    await state.clear()
    await callback.answer()

@barber_router.callback_query(BarberBlockedSlotsState.confirm_blocked_slot, F.data == "cancel_blocked")
async def cancel_blocked_slot(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        text='⚠️ <b>Блокировка отменена!</b>\n\n'
             '👇 <b>Перейди в главное меню, для выбора действия:</b>',
        reply_markup=back_to_main_menu_kb
    )
    await state.clear()
    await callback.answer()