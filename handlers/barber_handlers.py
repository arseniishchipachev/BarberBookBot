from aiogram import Router, F
from config import config

from database.models import Appointment, Schedule, RequestStatus
from filters.role import BarberFilter
from aiogram.filters import CommandStart, StateFilter
from aiogram import types
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import delete, select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from database.repository import BarberRepository
from datetime import datetime
from handlers.states import BarberScheduledState, BarberWeekendState
from keyboards.barber_kb import main_menu_kb, get_cancel_reasons_kb, get_barber_dates_kb, back_to_schedule_dates_kb, \
    get_schedule_day_kb, get_reason_for_weekend_kb, back_to_dates_or_schedule_kb, confirm_weekend_kb, \
    back_to_main_menu_kb
from keyboards.admin_kb import admin_weekend_request_kb

barber_router = Router(name='barber')
barber_router.message.filter(BarberFilter())
barber_router.callback_query.filter(BarberFilter())

@barber_router.message(CommandStart())
async def barber_command_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Привет, мастер! Это твоя рабочая панель управления.\n\n"
            "Здесь ты можешь быстро настроить свой сегодняшний рабочий день, закрыть время\n"
            " для спонтанных клиентов или запланировать отдых.\n\n"
            "👇 Выбери нужное действие:", reply_markup=main_menu_kb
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

@barber_router.callback_query(F.data.startswith("barber_cancel:"))
async def choose_cancel_reason(callback: types.CallbackQuery):
    booking_id = int(callback.data.split(":")[1])

    await callback.message.edit_text(
        f"Укажите причину отмены записи #{booking_id}:",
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
    await session.commit()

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

    for admin_id in config.tg_bot.admin_ids:
        try:
            await callback.bot.send_message(
                chat_id=admin_id,
                text=(
                    f"🚨 <b>Мастер отменил запись #{booking_id}!</b>\n\n"
                    f"🕒 Время: {booking_time}\n"
                    f"❓ Причина: {reason_text}"
                )
            )
        except TelegramAPIError:
            pass

    await callback.message.edit_text(
        f"❌ <b>Запись #{booking_id} отменена.</b>\nПричина: {reason_text}\nКлиент и админ оповещены."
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

@barber_router.callback_query(StateFilter(BarberScheduledState.choosing_date, BarberWeekendState.choosing_date), F.data.startswith("dates_page:"))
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

    schedule = await barber_repo.get_schedule_for_date(barber.id, selected_date)

    if schedule is not None and not schedule.is_working_day:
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
            func.date(Appointment.appointment_date) == selected_date
        )
        .order_by(Appointment.appointment_date)
    )
    result = await session.scalars(stmt)
    appointments: list[Appointment] = list(result.all())

    if schedule is not None and schedule.start_time and schedule.end_time:
        work_hours = f"{schedule.start_time:%H:%M} - {schedule.end_time:%H:%M}"
    else:
        work_hours = "10:00 - 22:00"
    text_lines = [
        f"<b>📅 Расписание на {formatted_date}:</b>",
        f"⏰ Смена: <b>{work_hours}</b>\n"
    ]

    if not appointments:
        text_lines.append("<i>Записей клиентов на этот день пока нет.</i>")
    else:
        text_lines.append(f"Всего клиентов: <b>{len(appointments)}</b>\n")
        for app in appointments:
            time_str = app.appointment_date.strftime("%H:%M")
            service_title = app.service.service_name if app.service else "Услуга не указана"
            client_name = app.user.full_name if app.user else "Клиент"

            text_lines.append(
                f"▫️ <b>{time_str}</b> — {service_title}\n"
                f"   👤 {client_name} (Запись #{app.id})\n"
            )

    await state.clear()
    await callback.message.edit_text(
        text="\n".join(text_lines),
        reply_markup=get_schedule_day_kb(appointments)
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
    date_for_weekend = datetime.strptime(user_data["weekend_date"], "%d.%m.%Y").date()

    await state.update_data(reason_for_weekend=reason)
    await state.set_state(BarberWeekendState.confirm_creation)

    await callback.message.edit_text(
        text=f"📊 <b>Проверь данные твоей заявки</b>\n\n"
             f"Пожалуйста, убедись, что вся информация указана верно. \n"
             f"Если нужно что-то исправить, просто нажми кнопку «❌ Отменить заявку»\n\n"
             f"Дата: {date_for_weekend}\n\n"
             f"Причина: {reason}",
        reply_markup=confirm_weekend_kb
        )
    await callback.answer()

@barber_router.callback_query(BarberWeekendState.confirm_creation, F.data == 'confirm_weekend')
async def confirm_creation_weekend(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_by_user_id(callback.from_user.id)
    date_for_weekend = datetime.strptime(user_data["weekend_date"], "%d.%m.%Y").date()
    reason = user_data["reason_weekend"]

    created_weekend = await barber_repo.create_weekend_request(
        barber_id=barber.id,
        target_date=date_for_weekend,
        reason=reason,
    )

    await callback.message.edit_text(
        text="🎉 Заявка успешно создана!\n\n"
             "Ожидайте подтверждения администратором",
        reply_markup=back_to_main_menu_kb
    )

    for admin_id in config.tg_bot.admin_ids:
        await callback.bot.send_message(
            chat_id=admin_id,
            text=f"📅 <b>Новая заявка на выходной</b>\n\n"
                 f"<b>Барбер:</b> {barber.name}\n"
                 f"<b>Дата: </b>{user_data['weekend_date']}\n"
                 f"<b>Причина: </b>{reason}",
            reply_markup=admin_weekend_request_kb(weekend_request_id=created_weekend.id)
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