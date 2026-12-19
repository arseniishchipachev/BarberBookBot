from datetime import datetime
from html import escape

from aiogram.exceptions import TelegramBadRequest

from config import SHOP_OPEN_TIME, SHOP_CLOSE_TIME

from aiogram import types, Router, F
from aiogram.filters import CommandStart, StateFilter, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from database.dto import BookingDTO
from database.models import UserRole
from database.repository import BarberRepository, ServiceRepository, UserRepository
from handlers.states import BookingState
from keyboards.admin_kb import back_to_admin_menu_kb
from keyboards.barber_kb import get_cancel_booking_by_barber_kb
from keyboards.barber_kb import main_menu_kb as barber_menu_kb
from keyboards.client_kb import (
    get_barber_kb,
    get_services_kb,
    get_final_booking_kb,
    check_book_kb,
    get_team_showcase_kb,
    get_barber_profile_kb,
    get_user_bookings_kb,
    get_dates_kb,
    get_time_slots_kb,
    phone_request_kb
)
from keyboards.client_kb import get_main_menu_kb
from keyboards.client_kb import services_kb as inline_services_kb
from keyboards.client_kb import show_info_kb as inline_show_info_kb
from keyboards.common import MAIN_MENU_TEXT, main_reply_kb
from services.schedule import get_work_day, get_working_dates
from services.slots import get_unavailable_slots, WORKING_HOURS
from utils.clock import now_local, today_local

user_private_router = Router()

@user_private_router.message(CommandStart(deep_link=True))
async def start_with_invite(message: Message, command: CommandObject, session: AsyncSession, user_role: UserRole):
    token = command.args
    if user_role == UserRole.ADMIN:
        await message.answer(
            text="⚠️ <b>Это ссылка-приглашение для барбера.</b>\n\n"
                 "Перешли её мастеру, которого хочешь добавить в систему.",
            reply_markup=back_to_admin_menu_kb
        )
        return

    user_repo = UserRepository(session)
    user = await user_repo.get_or_create(
        tg_id=message.from_user.id,
        full_name=message.from_user.full_name,
    )

    barber_repo = BarberRepository(session)
    barber = await barber_repo.bind_barber_by_token(token, user.id)
    if barber is None:
        await message.answer(
            text="😔 Ссылка недействительна или уже использована",
            reply_markup=inline_show_info_kb
        )
    else:
        name = escape(barber.full_name)
        await message.answer(
            text=f"✅ Привет, {name}!\n\n"
                 f"Твой аккаунт привязан, теперь тебе доступна панель барбера.",
            reply_markup=main_reply_kb
        )
        await message.answer(
            text="👇 <b>Выбери нужное действие:</b>",
            reply_markup=barber_menu_kb
        )

@user_private_router.message(CommandStart())
async def command_start(message: types.Message, state: FSMContext, session: AsyncSession, user_role: UserRole):
    await state.clear()

    user_repo = UserRepository(session)
    await user_repo.get_or_create(
        tg_id=message.from_user.id,
        full_name=message.from_user.full_name,
    )

    await message.answer(
        "👋 Привет! Я BarberBook Bot — твой личный помощник для быстрой записи на стрижку и уход.\n\n"
        "Здесь ты можешь выбрать своего мастера, определиться с услугой и занять удобное время всего за пару кликов.",
        reply_markup=main_reply_kb
    )
    await message.answer(
        "👇 <b>Выбери нужное действие:</b>",
        reply_markup=get_main_menu_kb(user_role == UserRole.ADMIN)
    )

@user_private_router.message(F.text == MAIN_MENU_TEXT)
async def command_main_menu(message: types.Message, state: FSMContext, user_role: UserRole):
    await state.clear()
    await message.answer(
        "Здесь ты можешь выбрать интересующую тебя услугу и проверить свои актуальные записи к барберу\n\n"
        "👇 <b>Выбери нужное действие:</b>",
        reply_markup=get_main_menu_kb(user_role == UserRole.ADMIN)
    )

@user_private_router.callback_query(F.data == 'to_main_menu')
async def process_to_main_menu(callback: types.CallbackQuery, state: FSMContext, user_role: UserRole):
    await state.clear()
    await callback.message.edit_text(
        text="Здесь ты можешь выбрать интересующую тебя услугу и проверить свои актуальные записи:\n\n👇 <b>Выбери нужное действие:</b>",
        reply_markup=get_main_menu_kb(user_role == UserRole.ADMIN)
    )
    await callback.answer()


@user_private_router.callback_query(F.data == 'my_bookings')
async def process_book_now(callback: types.CallbackQuery, session: AsyncSession):
    barber_repo = BarberRepository(session)
    bookings = await barber_repo.get_user_bookings(callback.from_user.id)
    if not bookings:
        await callback.message.edit_text(
            text="На данный момент у вас нет активных записей.",
            reply_markup=check_book_kb
        )
        await callback.answer()
        return

    text_lines = ["📋 <b>Ваши актуальные записи:</b>\n"]
    for appointment, barber in bookings:
        formatted_date = appointment.appointment_date.strftime("%d.%m.%Y в %H:%M")
        service_name = escape(appointment.service_name)
        service_price = appointment.service_price
        if service_price is not None:
            service_name += f" ({service_price} ₽)"
        text_lines.append(
            f"▫️ <b>Услуга:</b> {service_name}\n"
            f"💈 <b>Барбер:</b> {escape(barber.full_name)}\n"
            f"📅 <b>Время:</b> {formatted_date}\n"
        )
    text_lines.append("👇 <i>Нажмите на кнопку ниже, чтобы отменить запись:</i>")

    await callback.message.edit_text(
        text="\n".join(text_lines),
        reply_markup=get_user_bookings_kb(bookings)
    )
    await callback.answer()


@user_private_router.callback_query(F.data.startswith('cancel_user_booking:'))
async def cancel_user_booking(callback: types.CallbackQuery, session: AsyncSession):
    booking_id = int(callback.data.split(':')[1])
    barber_repo = BarberRepository(session)

    success = await barber_repo.delete_booking(booking_id, callback.from_user.id)
    if success:
        await process_book_now(callback, session)
    else:
        await callback.answer("❌ Не удалось найти или отменить запись.", show_alert=True)


@user_private_router.callback_query(StateFilter(None, BookingState.choosing_service), F.data == 'show_services')
async def show_services(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BookingState.choosing_category)
    await callback.message.edit_text(
        "🗂 Каталог услуг\n\n"
        "Мы разделили наш прайс на удобные категории. Выбери нужный раздел, чтобы посмотреть доступные услуги и цены.\n\n"
        "👇 Выбери категорию:",
        reply_markup=inline_services_kb
    )
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_category, F.data.in_({'haircut', 'beard', 'category_care_packages'}))
async def haircut(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    category_code = callback.data
    await state.update_data(category=category_code)
    await state.set_state(BookingState.choosing_service)

    service_repo = ServiceRepository(session)
    services = await service_repo.get_services_by_category(category_code)
    await callback.message.edit_text(
        text="👇 Выбери услугу из списка ниже:",
        reply_markup=get_services_kb(services)
    )
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_service, F.data.startswith('select_service:'))
async def select_barber(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    service_id = int(callback.data.split(':')[1])

    service_repo = ServiceRepository(session)
    service = await service_repo.get_service_by_id(service_id)
    if service is None:
        await state.clear()
        await callback.message.edit_text(text="😔 Эта услуга больше недоступна.", reply_markup=inline_show_info_kb)
        await callback.answer()
        return

    await state.update_data(service_id=service_id)
    user_data = await state.get_data()

    barber_repo = BarberRepository(session)
    if user_data.get('flow') == 'from_barber':
        await state.set_state(BookingState.choosing_date)
        barber_id = user_data['barber_id']
        working_dates = await get_working_dates(barber_repo, barber_id, 0)

        if not working_dates:
            working_dates = await get_working_dates(barber_repo, barber_id, 1)
            await callback.message.edit_text(
                text="<b>🗒 На этой неделе у мастера нет рабочих дней.\n\n"
                     "Список свободных дат отображается со следующей недели:</b> 👇",
                reply_markup=get_dates_kb(1, working_dates)
            )
            await callback.answer()
            return

        await callback.message.edit_text(
            text=f"✂️ <b>Выбрана услуга:</b> {service.service_name} ({service.price} ₽)\n\n👇 <b>Выберите дату записи:</b>",
            reply_markup=get_dates_kb(0, working_dates)
        )
    else:
        await state.set_state(BookingState.choosing_barber)
        active_barbers = await barber_repo.get_active_barbers()

        barbers_text_list = "\n".join(
            f"💈 <b>{escape(b.name)}</b> — <i>{escape(b.description)}</i>"
            for b in active_barbers
        )
        await callback.message.edit_text(
            text=f"✂️ <b>Выбрана услуга:</b> {escape(service.service_name)} ({service.price} ₽)\n\n"
                 f"<b>Наши мастера:</b>\n{barbers_text_list}\n\n"
                 f"👇 <b>Выберите мастера для записи:</b>",
            reply_markup=get_barber_kb(active_barbers)
        )
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_barber, F.data == 'back_to_category')
async def back_to_services(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    category = user_data.get('category')

    await state.set_state(BookingState.choosing_service)
    service_repo = ServiceRepository(session)
    services = await service_repo.get_services_by_category(category)

    await callback.message.edit_text("👇 <b>Выберите услугу из списка ниже:</b>", reply_markup=get_services_kb(services))
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_barber, F.data.startswith('select_barber:'))
async def process_barber_selected(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    barber_id = int(callback.data.split(':')[1])
    await state.update_data(barber_id=barber_id)
    await state.set_state(BookingState.choosing_date)
    barber_repo = BarberRepository(session)

    working_dates = await get_working_dates(barber_repo, barber_id, 0)

    if not working_dates:
        working_dates = await get_working_dates(barber_repo, barber_id, 1)
        await callback.message.edit_text(
            text="<b>🗒 На этой неделе у мастера нет рабочих дней.\n\n"
                 "Список свободных дат отображается со следующей недели:</b> 👇",
            reply_markup=get_dates_kb(1, working_dates)
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        text="👇 <b>Выберите удобную дату:</b>",
        reply_markup=get_dates_kb(0, working_dates)
    )
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_date, F.data == 'back_to_barbers')
async def back_to_barbers(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()

    if user_data.get('flow') == 'from_barber':
        await state.set_state(BookingState.choosing_service)
        category = user_data.get("category")
        service_repo = ServiceRepository(session)
        services = await service_repo.get_services_by_category(category)
        await callback.message.edit_text(
            text="👇 <b>Выберите услугу из списка ниже:</b>",
            reply_markup=get_services_kb(services)
        )
    else:
        await state.set_state(BookingState.choosing_barber)
        barber_repo = BarberRepository(session)
        barbers = await barber_repo.get_active_barbers()
        await callback.message.edit_text(
            text="👇 <b>Выбери мастера для записи:</b>",
            reply_markup=get_barber_kb(barbers)
        )
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_date, F.data.startswith('dates_page:'))
async def process_dates_pagination(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    page = int(callback.data.split(':')[1])

    user_data = await state.get_data()
    barber_id = user_data['barber_id']
    barber_repo = BarberRepository(session)

    working_dates = await get_working_dates(barber_repo, barber_id, page)
    if not working_dates:
        await callback.message.edit_text(
            text="<b>На этой неделе у мастера нет рабочих дней. Выбери другую неделю </b>👇",
            reply_markup=get_dates_kb(page, working_dates)
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        text="👇 <b>Выберите удобную дату:</b>",
        reply_markup=get_dates_kb(page, working_dates)
    )
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_date, F.data.startswith('select_date:'))
async def process_date_selected(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    date_str = callback.data.split(':')[1]
    await state.update_data(selected_date=date_str)

    data = await state.get_data()
    barber_id = data["barber_id"]
    target_date = datetime.strptime(date_str, "%Y-%m-%d").date()

    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_barber_by_id(barber_id)
    if barber is None or not barber.can_book_on(target_date):
        await callback.answer("Мастер недоступен для записи на эту дату.", show_alert=True)
        return

    work_day = await get_work_day(barber_repo,barber_id, target_date)

    if not work_day.is_working:
        await callback.answer(
            "😴 У мастера в этот день выходной! Пожалуйста, выберите другую дату.",
            show_alert=True
        )
        return

    unavailable_slots = await get_unavailable_slots(barber_repo, barber_id, target_date)

    if all(slot in unavailable_slots for slot in WORKING_HOURS):
        await callback.answer(
            "😔 На этот день свободного времени не осталось. Пожалуйста, выберите другую дату.",
            show_alert=True
        )
        return

    work_hours = f"{work_day.start_time:%H:%M} - {work_day.end_time:%H:%M}"

    await callback.message.edit_text(
        text=f"Выбрана дата: <b>{target_date.strftime('%d.%m.%Y')}</b>\n"
             f"Рабочие часы мастера: {work_hours}\n\n"
             f"Выберите свободное время:",
        reply_markup=get_time_slots_kb(unavailable_slots)
    )
    await state.set_state(BookingState.choosing_time)
    await callback.answer()


@user_private_router.callback_query(BookingState.choosing_time, F.data == 'back_to_dates')
async def back_to_dates(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.set_state(BookingState.choosing_date)
    user_data = await state.get_data()
    barber_id = user_data["barber_id"]
    barber_repo = BarberRepository(session)

    working_dates = await get_working_dates(barber_repo, barber_id, 0)
    if not working_dates:
        working_dates = await get_working_dates(barber_repo, barber_id, 1)
        await callback.message.edit_text(
            text="<b>🗒 На этой неделе у мастера нет рабочих дней.\n\n"
                 "Список свободных дат отображается со следующей недели:</b> 👇",
            reply_markup=get_dates_kb(1, working_dates)
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        text="👇 <b>Выберите удобную дату:</b>",
        reply_markup=get_dates_kb(0, working_dates)
    )
    await callback.answer()

async def build_booking_summary(session: AsyncSession, data: dict) -> str | None:
    service_repo = ServiceRepository(session)
    service = await service_repo.get_service_by_id(data["service_id"])
    if service is None:
        return None

    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_barber_by_id(data["barber_id"])

    date_obj = datetime.strptime(data['selected_date'], "%Y-%m-%d")
    formatted_date = date_obj.strftime("%d.%m.%Y")

    summary_text = (
        "📋 <b>Проверьте данные вашей записи:</b>\n\n"
        f"✂️ <b>Услуга:</b> {escape(service.service_name)} ({service.price} ₽)\n"
        f"💈 <b>Мастер:</b> {escape(barber.name)}\n"
        f"📅 <b>Дата:</b> {formatted_date}\n"
        f"🕒 <b>Время:</b> {data['time_str']}\n\n"
        "Всё верно?"
    )
    return summary_text

@user_private_router.callback_query(BookingState.choosing_time, F.data.startswith('select_time:'))
async def process_time_selected(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    time_str = callback.data.split(":", 1)[1]
    data = await state.get_data()

    full_datetime_str = f"{data['selected_date']} {time_str}"
    await state.update_data(booking_datetime=full_datetime_str, time_str=time_str)

    data = await state.get_data()
    summary_text = await build_booking_summary(session, data)
    if summary_text is None:
        await state.clear()
        await callback.message.edit_text(text="😔 Эта услуга больше недоступна.", reply_markup=inline_show_info_kb)
        await callback.answer()
        return

    user_repo = UserRepository(session)
    user_data = await user_repo.get_by_id(callback.from_user.id)
    if not user_data or not user_data.phone:
        await state.set_state(BookingState.waiting_for_phone)
        try:
            await callback.message.delete()
        except TelegramBadRequest:
            await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(
            text="📞 <b>Остался последний шаг — номер телефона</b>\n\n"
                 "👇 Нажми на кнопку ниже, чтобы автоматически"
                 " отправить номер телефона:",
            reply_markup=phone_request_kb
        )
        await callback.answer()
        return

    await state.set_state(BookingState.confirm_booking)
    await callback.message.edit_text(text=summary_text, reply_markup=get_final_booking_kb())
    await callback.answer()


@user_private_router.message(BookingState.waiting_for_phone, F.contact)
async def process_phone_contact(message: types.Message, state: FSMContext, session: AsyncSession):
    phone = message.contact.phone_number
    if message.contact.user_id != message.from_user.id:
        await message.answer(
            text="😔 Это не твой номер. Нажми кнопку ниже, чтобы отправить свой:",
            reply_markup=phone_request_kb
        )
        return
    data = await state.get_data()

    user_repo = UserRepository(session)
    await user_repo.update_phone(message.from_user.id, phone)

    summary_text = await build_booking_summary(session, data)
    if summary_text is None:
        await state.clear()
        await message.answer(text="😔 Эта услуга больше недоступна.", reply_markup=inline_show_info_kb)
        return

    await state.set_state(BookingState.confirm_booking)
    await message.answer(text="✅ Номер сохранён!", reply_markup=main_reply_kb)
    await message.answer(text=summary_text, reply_markup=get_final_booking_kb())

@user_private_router.message(BookingState.waiting_for_phone, F.text)
async def process_waiting_phone(message: types.Message, state: FSMContext, session: AsyncSession):
    phone = message.text.strip()
    if not phone.removeprefix("+").isdigit() or not 10 <= len(phone) <= 32:
        await message.answer(
            text="😔 Номер должен состоять только из цифр, в начале можно поставить +.\n\n"
                 "Длина номера — от 10 до 32 символов\n\n"
                 "👇 Отправь его ещё раз",
            reply_markup=phone_request_kb
        )
        return

    data = await state.get_data()
    user_repo = UserRepository(session)
    await user_repo.update_phone(message.from_user.id, phone)
    summary_text = await build_booking_summary(session, data)
    if summary_text is None:
        await state.clear()
        await message.answer(text="😔 Эта услуга больше недоступна.", reply_markup=inline_show_info_kb)
        return

    await state.set_state(BookingState.confirm_booking)
    await message.answer(text="✅ Номер сохранён!", reply_markup=main_reply_kb)
    await message.answer(text=summary_text, reply_markup=get_final_booking_kb())

@user_private_router.callback_query(BookingState.confirm_booking, F.data == 'confirm_booking')
async def confirm_booking(callback: types.CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    barber_repo = BarberRepository(session)

    booking_dt = datetime.strptime(user_data["booking_datetime"], "%Y-%m-%d %H:%M")

    if booking_dt <= now_local():
        unavailable_slots = await get_unavailable_slots(
            barber_repo, user_data["barber_id"], booking_dt.date()
        )
        await callback.message.edit_text(
            text="⏰ Это время уже прошло. Выберите другое:",
            reply_markup=get_time_slots_kb(unavailable_slots)
        )
        await state.set_state(BookingState.choosing_time)
        await callback.answer()
        return

    booking_dto = BookingDTO(
        id=0,
        user_id=callback.from_user.id,
        barber_id=user_data["barber_id"],
        service_id=user_data["service_id"],
        date_time=booking_dt
    )
    created_booking = await barber_repo.add_booking(booking_dto)

    if created_booking is None:
        service_repo = ServiceRepository(session)
        if await service_repo.get_service_by_id(booking_dto.service_id) is None:
            await state.clear()
            await callback.message.edit_text(
                text="😔 Эта услуга больше недоступна.",
                reply_markup=inline_show_info_kb
            )
            await callback.answer()
            return

        target_date = booking_dt.date()
        barber = await barber_repo.get_barber_by_id(booking_dto.barber_id)
        if barber is None or not barber.can_book_on(target_date):
            await state.clear()
            await callback.message.edit_text(
                text="😔 Мастер больше недоступен для записи на эту дату.",
                reply_markup=inline_show_info_kb
            )
            await callback.answer()
            return

        booked_slots = await get_unavailable_slots(barber_repo, user_data["barber_id"], target_date)
        await callback.message.edit_text(
            text="😔 Это время только что заняли. Выберите другое",
            reply_markup=get_time_slots_kb(booked_slots)
        )
        await state.set_state(BookingState.choosing_time)
        await callback.answer()
        return

    await callback.message.edit_text(
        text=f"🎉 <b>Вы успешно записаны!</b>\n\nЖдем вас {booking_dt.strftime('%d.%m.%Y в %H:%M')}.",
        reply_markup=check_book_kb
    )

    barber = await barber_repo.get_barber_by_id(user_data["barber_id"])

    user_repo = UserRepository(session)
    client = await user_repo.get_by_id(callback.from_user.id)

    service_repo = ServiceRepository(session)
    service = await service_repo.get_service_by_id(user_data["service_id"])
    name_service = escape(service.service_name)

    client_name = escape(callback.from_user.full_name)
    client_phone = client.phone if client and client.phone else "не указан"
    client_username = f"@{callback.from_user.username}" if callback.from_user.username else "без username"
    date_str = booking_dt.strftime('%d.%m.%Y в %H:%M')

    barber_text = (
        f"🔔 <b>Новая запись!</b>\n\n"
        f"👤 Клиент: {client_name} ({client_username})\n"
        f"📱 Номер клиента: {client_phone}\n"
        f"🕒 Время: {date_str}\n"
        f"✂️ Услуга: {escape(name_service)}\n"
    )

    if barber and barber.user_id:
        await callback.bot.send_message(
            chat_id=barber.user_id,
            text=barber_text,
            reply_markup=get_cancel_booking_by_barber_kb(booking_id=created_booking)
        )

    await state.clear()
    await callback.answer()


@user_private_router.callback_query(BookingState.confirm_booking, F.data == 'cancel_booking')
async def cancel_booking(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(text="❌ <b>Запись отменена.</b>", reply_markup=None)
    await state.clear()
    await callback.answer()


@user_private_router.callback_query(F.data == 'show_info')
async def show_info(callback: types.CallbackQuery):
    text = (
        "💈 <b>О барбершопе BarberBook</b>\n\n"
        "Мы — пространство стиля, комфорта и классических традиций бритья.\n\n"
        "📍 <b>Наш адрес:</b> ул. Маяковская, д. 10 (3 минуты пешком)\n"
        f"⏰ <b>График работы:</b> Каждый день с {SHOP_OPEN_TIME:%H:%M} до {SHOP_CLOSE_TIME:%H:%M}\n"
        "📞 <b>Телефон:</b> +7 (999) 123-45-67\n\n"
        "☕ <b>Для наших гостей:</b> Зона отдыха, свежий кофе и напитки — абсолютно бесплатно!\n\n"
        "👇 <b>Связь с нами и соцсети:</b>"
    )
    await callback.message.edit_text(text=text, parse_mode="HTML", reply_markup=inline_show_info_kb)
    await callback.answer()


@user_private_router.callback_query(F.data == 'show_team')
async def start_booking_with_barber(callback: types.CallbackQuery, session: AsyncSession):
    barber_repo = BarberRepository(session)
    active_barbers = await barber_repo.get_active_barbers()
    await callback.message.edit_text(
        text="👇 Выберите мастера для записи:",
        reply_markup=get_team_showcase_kb(active_barbers)
    )
    await callback.answer()


@user_private_router.callback_query(F.data.startswith('show_barber_info:'))
async def show_barber_profile(callback: types.CallbackQuery, session: AsyncSession):
    barber_id = int(callback.data.split(':')[1])
    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_barber_by_id(barber_id)
    if barber is None or not barber.can_book_on(today_local()):
        await callback.answer("Мастер недоступен для записи.", show_alert=True)
        return

    text = (
        f"💈 <b>Мастер:</b> {escape(barber.name)}\n"
        f"ℹ️ <b>О мастере:</b> <i>{escape(barber.description)}</i>"
    )
    await callback.message.edit_text(text=text, reply_markup=get_barber_profile_kb(barber.id))
    await callback.answer()


@user_private_router.callback_query(F.data.startswith('book_with_barber:'))
async def start_booking_from_barber(callback: types.CallbackQuery, state: FSMContext):
    barber_id = int(callback.data.split(':')[1])
    await state.update_data(barber_id=barber_id, flow="from_barber")
    await state.set_state(BookingState.choosing_category)
    await callback.message.edit_text(
        text="👇 <b>Мастер выбран! Теперь выберите категорию услуг:</b>\n\n"
             "Мы разделили наш прайс на удобные категории. Выбери нужный раздел, чтобы посмотреть доступные услуги и цены.",
        reply_markup=inline_services_kb
    )
    await callback.answer()
