import logging
import secrets
from config import SHOP_OPEN_TIME, SHOP_CLOSE_TIME
from datetime import date, time, timedelta
from html import escape

from aiogram import Bot, Router, F
from aiogram import types
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from aiogram.utils.deep_linking import create_start_link
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import RequestStatus, AppointmentStatus, Appointment
from database.repository import BarberRepository, AppointmentRepository, ServiceRepository
from filters.role import AdminFilter
from handlers.states import AdminChangeServiceState, AdminNewServiceState, AdminChangeBarberState, AdminNewBarberState, \
    AdminScheduleState
from keyboards.admin_kb import admin_menu_kb, slots_today_kb, \
    services_menu_kb, add_service_or_back_to_admin_menu_kb, get_service_kb, back_to_choose_service_kb, get_field_kb \
    , get_new_category_kb, back_to_field_for_service_kb, confirm_change_service_kb, \
    back_to_admin_menu_kb, back_to_admin_menu_or_services_kb, \
    get_category_for_new_service_kb, back_to_category_services_kb, confirm_add_service_kb, barbers_menu_kb, \
    back_to_barbers_kb, get_all_barbers_kb \
    , back_to_barbers_or_admin_menu_kb, get_field_for_barber_kb, back_to_barbers_field_kb, get_available_barbers_kb, \
    confirm_change_barber_kb, back_to_all_barbers_or_admin_menu_kb, back_to_make_new_barber_kb, \
    confirm_adding_new_barber_kb, \
    choose_request_kb, confirm_or_cancel_request_kb, back_to_request_kb, get_barbers_for_schedule, choose_schedule_kb, \
    get_schedule_dates_kb, \
    choose_work_time_kb, confirm_make_schedule_kb, back_to_schedule_templates_kb, back_to_choose_work_time_kb, \
    get_dismissal_appointments_kb, confirm_barber_dismissal_kb
from keyboards.client_kb import get_main_menu_kb
from keyboards.common import MAIN_MENU_TEXT, REASON_MAP
from services.schedule import keep_booked_days_working, get_status_change, find_dismissal_date
from utils.clock import today_local, now_local

admin_router = Router(name="admin")
admin_router.message.filter(AdminFilter())
admin_router.callback_query.filter(AdminFilter())

logger = logging.getLogger(__name__)

@admin_router.message(F.text == MAIN_MENU_TEXT)
async def main_menu_reply(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        text="Здесь ты можешь выбрать интересующую тебя услугу и проверить свои актуальные записи к барберу\n\n"
        "👇 <b>Выбери нужное действие:</b>",
        reply_markup=get_main_menu_kb(True)
    )

@admin_router.callback_query(F.data == 'admin_menu')
async def admin_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        text="⚡️ <b>Панель управления администратора</b>\n\n"
             "Добро пожаловать в систему управления барбершопом.\n\n"
             "Здесь ты можешь контролировать записи клиентов, "
             "обрабатывать запросы мастеров и редактировать услуги.\n\n"
             "👇 Выбери необходимый раздел:",
        reply_markup=admin_menu_kb
    )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("confirm_weekend_for_barber:"))
async def confirm_barber_request(callback: types.CallbackQuery, session: AsyncSession):
    request_id = int(callback.data.split(":")[1])
    barber_repo = BarberRepository(session)

    weekend_request = await barber_repo.approve_weekend_request(request_id)
    if weekend_request is None:
        await callback.answer("Заявка уже обработана или не найдена", show_alert=True)
        return

    await callback.message.edit_text(
        text="✅ <b>Одобрено</b>",
        reply_markup=back_to_request_kb
        )

    barber = await barber_repo.get_barber_by_id(weekend_request.barber_id)
    if barber and barber.user_id:
        try:
            await callback.bot.send_message(
                chat_id=barber.user_id,
                text=f"✅ Твой выходной на {weekend_request.date:%d.%m.%Y} одобрен",
            )
        except TelegramAPIError as error:
            logger.warning("Не удалось уведомить барбера %s: %s", barber.user_id, error)

    await callback.answer()

@admin_router.callback_query(F.data.startswith("cancel_weekend_for_barber:"))
async def cancel_barber_weekend(callback: types.CallbackQuery, session: AsyncSession):
    request_id = int(callback.data.split(":")[1])
    barber_repo = BarberRepository(session)

    weekend_request = await barber_repo.cancel_weekend_request(request_id)
    if weekend_request is None:
        await callback.answer("Заявка уже обработана или не найдена", show_alert=True)
        return

    await callback.message.edit_text(
        text="❌ <b>Заявка отклонена!</b>",
        reply_markup=back_to_request_kb
    )

    barber = await barber_repo.get_barber_by_id(weekend_request.barber_id)
    if barber and barber.user_id:
        try:
            await callback.bot.send_message(
                chat_id=barber.user_id,
                text=f"❌ Твой выходной на {weekend_request.date:%d.%m.%Y} отклонен!\n\n"
                     "Напиши админу для выяснения деталей.",
            )
        except TelegramAPIError as error:
            logger.warning("Не удалось уведомить барбера %s: %s", barber.user_id, error)

    await callback.answer()

@admin_router.callback_query(F.data == "admin_slots_today")
async def check_month_slots(callback: CallbackQuery):
    await callback.message.edit_text(
        text="📅 <b>Расписание</b>\n\n"
             "В этом меню ты можешь выбрать необходимый тебе день"
             " и посмотреть все актуальные записи.\n\n"
             "👇 <b>Выбери интересующий тебя день:</b>",
        reply_markup=get_schedule_dates_kb(0, "admin_day", "admin_day_page", "admin_menu")
    )
    await callback.answer()

@admin_router.callback_query(F.data.startswith("admin_day_page:"))
async def paginate_month_slots(callback: CallbackQuery):
    page = int(callback.data.split(":")[1])
    await callback.message.edit_reply_markup(
        reply_markup=get_schedule_dates_kb(page, "admin_day", "admin_day_page", "admin_menu")
    )
    await callback.answer()

@admin_router.callback_query(F.data.startswith("admin_day:"))
async def show_day_slots(callback: CallbackQuery, session: AsyncSession):
    date_str = callback.data.split(":")[1]
    target_date = date.fromisoformat(date_str)

    text_lines = [f"📅 <b>Расписание на {target_date:%d.%m.%Y}</b>\n\n"]
    appointment_repo = AppointmentRepository(session)
    appointments = await appointment_repo.get_appointments_by_date(target_date)
    if not appointments:
        text_lines.append("<i>Записей на этот день нет.</i>")
        await callback.message.edit_text(
            text="".join(text_lines),
            reply_markup=back_to_admin_menu_kb
        )
        await callback.answer()
        return

    for app in appointments:
        time_app = app.appointment_date.strftime("%H:%M")
        barber = escape(app.barber.full_name)
        if app.status == AppointmentStatus.BLOCKED:
            reason_block = app.block_reason
            text_reason = REASON_MAP.get(reason_block, "Без причины")
            text_lines.append(
                f"{time_app}🔒 - заблокирован, мастер:{barber}\n"
                f"Причина:{text_reason}\n"
            )
        else:
            client = escape(app.user.full_name) if app.user else "Клиент без имени"
            text_lines.append(
                f"{time_app} - мастер: 👤{barber}, клиент: {client}\n"
            )

    await callback.message.edit_text(
        text="".join(text_lines),
        reply_markup=slots_today_kb(appointments)
    )
    await callback.answer()

async def _cancel_appointment_and_notify(
    bot: Bot, appointment_repo: AppointmentRepository, appointment: Appointment
) -> str:
    is_blocked = appointment.status == AppointmentStatus.BLOCKED
    slot_dt = appointment.appointment_date
    barber_tg_id = appointment.barber.user_id
    client_tg_id = appointment.user_id
    client_name = escape(appointment.user.full_name) if appointment.user else "Клиент"
    service_name = escape(appointment.service_name)
    date_time_text = (
        f"📅 <b>Дата:</b> {slot_dt:%d.%m.%Y}\n"
        f"🕒 <b>Время:</b> {slot_dt:%H:%M}"
    )

    await appointment_repo.delete_appointment(appointment)

    if is_blocked:
        barber_text = f"🔓 <b>Администратор снял блокировку слота</b>\n\n{date_time_text}"
        admin_text = "🔓 Слот разблокирован. Мастер получил уведомление."
    else:
        barber_text = (
            f"❌ <b>Запись отменена администратором</b>\n\n"
            f"{date_time_text}\n"
            f"✂️ <b>Услуга:</b> {service_name}\n"
            f"👤 <b>Клиент:</b> {client_name}"
        )
        admin_text = "✅ Запись отменена. Мастер и клиент получили уведомления."

    if barber_tg_id:
        try:
            await bot.send_message(chat_id=barber_tg_id, text=barber_text)
        except TelegramAPIError as error:
            logger.warning("Не удалось уведомить барбера %s: %s", barber_tg_id, error)

    if not is_blocked and client_tg_id:
        try:
            await bot.send_message(
                chat_id=client_tg_id,
                text=(
                    f"❌ <b>Ваша запись отменена администратором</b>\n\n"
                    f"{date_time_text}\n"
                    f"✂️ <b>Услуга:</b> {service_name}\n\n"
                    f"Приносим извинения! Вы можете записаться на другое время."
                )
            )
        except TelegramAPIError as error:
            logger.warning("Не удалось уведомить клиента %s: %s", client_tg_id, error)

    return admin_text


@admin_router.callback_query(F.data.startswith("admin_cancel:"))
async def cancel_appointment(callback: CallbackQuery, session: AsyncSession):
    appointment_id = int(callback.data.split(":")[1])
    appointment_repo = AppointmentRepository(session)

    appointment = await appointment_repo.get_appointment_by_id(appointment_id, for_update=True)
    if appointment is None:
        admin_text = "😔 Такой записи уже нет в базе."
    elif appointment.appointment_date < now_local():
        admin_text = "😔 Это время уже прошло"
    else:
        admin_text = await _cancel_appointment_and_notify(callback.bot, appointment_repo, appointment)

    await callback.message.edit_text(text=admin_text, reply_markup=back_to_admin_menu_kb)
    await callback.answer()


@admin_router.callback_query(F.data == "services")
async def services_panel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "⚙️ <b>Здесь ты можешь добавить, изменить или удалить услугу.</b>\n\n"
        "👇 Выбери интересующее тебя действие:",
        reply_markup=services_menu_kb
    )
    await callback.answer()


@admin_router.callback_query(F.data == "change_service")
async def change_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession, notice: str = ""):
    service_repo = ServiceRepository(session)
    services_data = await service_repo.get_all_services()

    if not services_data:
        await callback.message.edit_text(
            text=notice + '😔 <b>На данный момент в базе нет услуг, которые вы бы могли изменить.</b>\n\n'
                 'Так как база пуста, ты можешь создать новую услугу или перейти в главное меню.\n\n'
                 '👇 Выбери интересующее тебя действие:',
            reply_markup=add_service_or_back_to_admin_menu_kb
        )
        await callback.answer()
        return

    await state.set_state(AdminChangeServiceState.choosing_service)

    text_lines = [notice, "✂️ <b>Все доступные услуги:</b>\n\n"]
    for service in services_data:
        service_name = escape(service.service_name)
        text_lines.append(f"<b>{service_name}:</b> {service.price} ₽\n")

    await callback.message.edit_text(
        text=''.join(text_lines),
        reply_markup=get_service_kb(services_data)
    )
    await callback.answer()


CATEGORY_MAP = {
    "haircut": "✂️ Волосы",
    "beard": "🧔 Борода",
    "category_care_packages": "🧴 Уход и Комплексы"
}


@admin_router.callback_query(StateFilter(AdminChangeServiceState.choosing_service, AdminChangeServiceState.waiting_for_value,
                             AdminChangeServiceState.choosing_category), F.data.startswith('admin_service:'))
async def choosing_field_for_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    service_id = int(callback.data.split(":")[1])
    service_repo = ServiceRepository(session)
    service_data = await service_repo.get_service_by_id(service_id)

    if not service_data:
        await callback.message.edit_text(
            text='😔 <b>Такого сервиса не существует или его удалили.</b>',
            reply_markup=back_to_choose_service_kb
        )
        await callback.answer()
        return

    name_service = escape(service_data.service_name)
    description_service = escape(service_data.description)
    category_code = service_data.category_services
    category = CATEGORY_MAP.get(category_code)

    await state.update_data(service_id=service_id)
    await state.set_state(AdminChangeServiceState.choosing_field)

    await callback.message.edit_text(
        text=f'⚙️ <b>Редактирование услуги</b>\n\n'
             f'<b>• Название:</b> {name_service}\n'
             f'<b>• Категория:</b> {category}\n'
             f'<b>• Стоимость:</b> {service_data.price}₽\n'
             f'<b>• Описание:</b> {description_service}\n\n'
             '👇 <b>Выбери действие:</b>',
        reply_markup=get_field_kb(service_id)
    )
    await callback.answer()


@admin_router.callback_query(AdminChangeServiceState.choosing_field, F.data.startswith("admin_delete_service:"))
async def delete_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    service_id = int(callback.data.split(":", 1)[1])
    data = await state.get_data()
    if data.get("service_id") != service_id:
        await callback.answer("Сначала открой карточку этой услуги.", show_alert=True)
        return

    service_repo = ServiceRepository(session)
    service_name = await service_repo.delete_service(service_id)
    if service_name is None:
        notice = "😔 Услуга уже удалена.\n\n"
    else:
        notice = f"✅ Услуга «{escape(service_name)}» удалена.\n\n"

    await state.clear()
    await change_service(callback, state, session, notice)


FIELD_MAP = {
    "service_name": "Название",
    "price": "Стоимость",
    "description": "Описание"
}


@admin_router.callback_query(AdminChangeServiceState.choosing_field, F.data.startswith('admin_choosing_field:'))
async def change_field_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    field_code = callback.data.split(":")[1]
    field = FIELD_MAP.get(field_code)
    await state.update_data(field_code=field_code)
    user_data = await state.get_data()
    service_repo = ServiceRepository(session)
    service_data = await service_repo.get_service_by_id(user_data['service_id'])

    if not service_data:
        await callback.message.edit_text(
            text='😔 <b>Такого сервиса не существует или его удалили.</b>',
            reply_markup=back_to_choose_service_kb
        )
        await callback.answer()
        return

    if field_code == "category":
        await state.set_state(AdminChangeServiceState.choosing_category)
        await callback.message.edit_text(
            text="🗂 <b>Выбор категории услуги</b>\n\n"
                 "Пожалуйста, укажи, к какому разделу каталога относится данная услуга. "
                 "От этого зависит, в каком меню клиенты увидят её при онлайн-записи.\n\n"
                 "👇 <b>Выбери категорию из списка ниже:</b>",
            reply_markup=get_new_category_kb(user_data['service_id'])
        )
        await callback.answer()
        return

    current_value = escape(str(getattr(service_data, field_code)))
    await state.set_state(AdminChangeServiceState.waiting_for_value)

    if field_code == "price":
        await callback.message.edit_text(
            text="💰 <b>Изменение стоимости услуги</b>\n\n"
                 f"<b>Текущая цена:</b> {current_value} ₽\n\n"
                 "Отправь новую стоимость <b>одним числом</b>, без пробелов и знака рубля.\n"
                 "<i>Например: 1500</i>\n\n"
                 "👇 <b>Введи новую цену:</b>",
            reply_markup=back_to_field_for_service_kb(user_data['service_id'])
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        text=f'✏️ <b>Редактирование параметра услуги</b>\n\n'
             f'<b>Ты выбрал изменение параметра:</b> {field}.\n'
             f'<b>Текущее значение в системе:</b> {current_value}.\n\n'
             f'Пожалуйста, отправь в ответном сообщении новое значение для этого поля. '
             f'Бот автоматически проверит формат и обновит данные в базе.\n\n'
             f'👇 <b>Введи новое значение ниже:</b>',
        reply_markup=back_to_field_for_service_kb(user_data['service_id'])
    )
    await callback.answer()


@admin_router.callback_query(AdminChangeServiceState.choosing_category, F.data.startswith('new_category:'))
async def get_new_category(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    category_code = callback.data.split(":")[1]
    category = CATEGORY_MAP.get(category_code)

    user_data = await state.get_data()
    service_repo = ServiceRepository(session)
    service_data = await service_repo.get_service_by_id(user_data['service_id'])

    if not service_data:
        await callback.message.edit_text(
            text='😔 <b>Такого сервиса не существует или его удалили.</b>',
            reply_markup=back_to_choose_service_kb
        )
        await callback.answer()
        return

    old_category_code = service_data.category_services
    old_category = CATEGORY_MAP.get(old_category_code)

    await state.update_data(new_value=category_code)
    await state.set_state(AdminChangeServiceState.confirm)

    await callback.message.edit_text(
        text=f"🔄 <b>Подтверждение смены категории услуги</b>\n\n"
             f"Ты собираешься перенести услугу в другой раздел каталога. "
             f"Пожалуйста, проверь изменения перед сохранением в базу данных.\n\n"
             f"<b>• Было:</b> ❌ {old_category}\n"
             f"<b>• Станет:</b> 🟢 {category}\n\n"
             f"👇 Всё верно? Подтвердите действие:",
        reply_markup=confirm_change_service_kb
    )
    await callback.answer()


FIELD_MAX_LENGTH = {
    "service_name": 128,
    "description": 256,
}


@admin_router.message(AdminChangeServiceState.waiting_for_value, F.text)
async def enter_new_value(message: Message, state: FSMContext, session: AsyncSession):
    value = message.text.strip()
    if not value:
        await message.answer("😔 Значение не может быть пустым. Отправь его ещё раз:")
        return

    user_data = await state.get_data()
    field_code = user_data["field_code"]
    max_length = FIELD_MAX_LENGTH.get(field_code)

    if max_length and len(value) > max_length:
        await message.answer(
            f"😔 Слишком длинно: {len(value)} символов, а можно не больше {max_length}.\n"
            f"Сократи и отправь ещё раз:"
        )
        return

    service_repo = ServiceRepository(session)
    service_data = await service_repo.get_service_by_id(user_data['service_id'])

    if not service_data:
        await message.answer(
            text='😔 <b>Такого сервиса не существует или его удалили.</b>',
            reply_markup=back_to_choose_service_kb
        )
        return

    if user_data['field_code'] == 'price':
        try:
            price_value = int(value)
            if price_value <= 0:
                await message.answer(
                    text="😔 <b>Неверный формат, данные введены некорректно!</b>\n\n"
                         "👇 Напиши цену еще раз:",
                    reply_markup=back_to_field_for_service_kb(user_data['service_id'])
                )
                return

            await state.update_data(new_value=price_value)
            await state.set_state(AdminChangeServiceState.confirm)

            await message.answer(
                text=f"🔄 <b>Подтверждение смены цены услуги</b>\n\n"
                     f"Пожалуйста, проверь изменения перед сохранением в базу данных.\n\n"
                     f"<b>• Было:</b> ❌ {service_data.price}₽\n"
                     f"<b>• Станет:</b> 🟢 {price_value}₽\n\n"
                     f"👇 Всё верно? Подтверди действие:",
                reply_markup=confirm_change_service_kb
            )

        except ValueError:
            await message.answer(
                text="😔 <b>Неверный формат, данные введены некорректно!</b>\n\n"
                     "👇 Напиши цену еще раз:",
                reply_markup=back_to_field_for_service_kb(user_data['service_id'])
            )
        return

    await state.update_data(new_value=value)

    current_value = escape(str(getattr(service_data, user_data['field_code'])))
    escape_value = escape(value)
    await state.set_state(AdminChangeServiceState.confirm)

    await message.answer(
        text=f"🔄 <b>Подтверждение смены критерия услуги</b>\n\n"
             f"Пожалуйста, проверь изменения перед сохранением в базу данных.\n\n"
             f"<b>• Было:</b> ❌ {current_value}\n"
             f"<b>• Станет:</b> 🟢 {escape_value}\n\n"
             f"👇 Всё верно? Подтверди действие:",
        reply_markup=confirm_change_service_kb
    )


@admin_router.callback_query(AdminChangeServiceState.confirm, F.data == "confirm_change_service")
async def confirm_change_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    value = user_data["new_value"]
    field = user_data["field_code"]
    service_id = user_data["service_id"]

    service_repo = ServiceRepository(session)
    is_updated = await service_repo.update_service_field(service_id, field, value)
    if not is_updated:
        await state.set_state(AdminChangeServiceState.waiting_for_value)
        await callback.message.edit_text(
            text='😔 <b>Данные введены некорректно</b>\n\n'
                 'Введенное тобой название сервиса уже есть в базе, они не могут повторяться.\n\n'
                 '👇 Напиши название еще раз:',
            reply_markup=back_to_admin_menu_kb
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        text='🎉 Изменения успешно сохранены в базе!',
        reply_markup=back_to_admin_menu_kb
    )
    await state.clear()
    await callback.answer()


@admin_router.callback_query(AdminChangeServiceState.confirm, F.data == "cancel_change_service")
async def cancel_change_service(callback: CallbackQuery, state: FSMContext):
    await state.clear()

    await callback.message.edit_text(
        text="🛑 <b>Изменения отменены</b>\n\n"
             "Прежние параметры услуги сохранены без изменений.",
        reply_markup=back_to_admin_menu_or_services_kb
    )
    await callback.answer()


@admin_router.callback_query(F.data == "new_service")
async def new_service(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminNewServiceState.waiting_for_name)

    await callback.message.edit_text(
        text="🆕 <b>Добавление новой услуги</b>\n\n"
             "Пожалуйста, отправь в ответном сообщении название для этого сервиса.\n"
             "Название не должно содержать лишних пробелов или быть пустым.\n"
             "<b>Пример ввода:</b> Мужская стрижка\n\n"
             "👇 <b>Введи название новой услуги:</b>",
        reply_markup=back_to_admin_menu_or_services_kb
    )
    await callback.answer()


@admin_router.message(AdminNewServiceState.waiting_for_name, F.text)
async def waiting_name_service(message: Message, state: FSMContext, session: AsyncSession):
    name = message.text.strip()
    if not name:
        await message.answer("😔 Значение не может быть пустым. Отправь его ещё раз:")
        return

    max_length = FIELD_MAX_LENGTH.get("service_name")

    if max_length and len(name) > max_length:
        await message.answer(
            text=f"😔 Слишком длинно: {len(name)} символов, а можно не больше {max_length}.\n"
                 f"Сократи и отправь ещё раз:"
        )
        return

    service_repo = ServiceRepository(session)
    if await service_repo.is_service_name_taken(name):
        await message.answer("😔 Услуга с таким названием уже существует. Отправь другое название:")
        return

    await state.update_data(name=name)
    await state.set_state(AdminNewServiceState.waiting_for_description)

    await message.answer(
        text="✅ <b>Имя успешно сохранено!</b>\n\n"
             "Пожалуйста, отправь в ответном сообщении подробное описание услуги."
             " Оно будет отображаться клиентам при онлайн-записи.\n"
             "<b>Пример:</b> Классическая стрижка. Включает в себя мытье головы премиальным шампунем, "
             "массаж и укладку профессиональным стайлингом. (до 256 символов)\n\n"
             "👇 <b>Введи описание новой услуги:</b>",
        reply_markup=back_to_admin_menu_or_services_kb
    )


@admin_router.message(AdminNewServiceState.waiting_for_description, F.text)
async def waiting_description_service(message: Message, state: FSMContext):
    description = message.text.strip()
    if not description:
        await message.answer("😔 Значение не может быть пустым. Отправь его ещё раз:")
        return

    max_length = FIELD_MAX_LENGTH.get("description")

    if max_length and len(description) > max_length:
        await message.answer(
            text=f"😔 Слишком длинно: {len(description)} символов, а можно не больше {max_length}.\n"
                 f"Сократи и отправь ещё раз:"
        )
        return

    await state.update_data(description=description)
    await state.set_state(AdminNewServiceState.choosing_category)

    await message.answer(
        text="✅ <b>Описание успешно сохранено!</b>\n\n"
             "Пожалуйста, выбери категорию для нового сервиса с помощью инлайн-кнопок ниже.\n\n"
             "👇 <b>Выбери категорию из списка ниже:</b>",
        reply_markup=get_category_for_new_service_kb()
    )


@admin_router.callback_query(AdminNewServiceState.choosing_category, F.data == "back_to_description")
async def back_to_description_service(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminNewServiceState.waiting_for_description)
    await callback.message.edit_text(
        text="🗒 <b>Ты вернулся к описанию услуги!</b>\n\n"
             "Пожалуйста, отправь в ответном сообщении подробное описание услуги."
             " Оно будет отображаться клиентам при онлайн-записи.\n"
             "<b>Пример:</b> Классическая стрижка. Включает в себя мытье головы премиальным шампунем, "
             "массаж и укладку профессиональным стайлингом. (до 256 символов)\n\n"
             "👇 <b>Введи описание новой услуги:</b>",
        reply_markup=back_to_admin_menu_or_services_kb
    )
    await callback.answer()


@admin_router.callback_query(AdminNewServiceState.choosing_category, F.data.startswith("category:"))
async def choose_category_service(callback: CallbackQuery, state: FSMContext):
    category = callback.data.split(":")[1]

    await state.update_data(category=category)
    await state.set_state(AdminNewServiceState.waiting_for_price)

    await callback.message.edit_text(
        text="✅ <b>Категория успешно привязана к услуге!</b>\n\n"
             "Пожалуйста, отправь мне в ответном сообщении стоимость этого сервиса.\n"
             "Присылай цену в виде обычного целого числа, без указания валюты и лишних знаков.\n"
             "<b>Пример ввода:</b> 1500\n\n"
             "👇 Введи стоимость услуги:",
        reply_markup=back_to_category_services_kb
    )
    await callback.answer()


@admin_router.callback_query(AdminNewServiceState.waiting_for_price, F.data == 'back_to_category')
async def back_to_category_service(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminNewServiceState.choosing_category)

    await callback.message.edit_text(
        text="🔠 <b>Ты вернулся к выбору категории услуги!</b>\n\n"
             "Пожалуйста, выбери категорию для нового сервиса с помощью инлайн-кнопок ниже.\n\n"
             "👇 <b>Выбери категорию из списка ниже:</b>",
        reply_markup=get_category_for_new_service_kb()
    )
    await callback.answer()


@admin_router.message(AdminNewServiceState.waiting_for_price, F.text)
async def waiting_for_price(message: Message, state: FSMContext):
    try:
        price = int(message.text.strip())
    except ValueError:
        await message.answer(
            "😔 Значение должно быть целым числом. Оно не может содержать пробелы и буквы, а так же знак рубля. Отправь его ещё раз:")
        return

    if price <= 0:
        await message.answer("😔 Стоимость должна быть больше нуля. Отправь её ещё раз:")
        return

    user_data = await state.get_data()
    name = escape(user_data["name"])
    description = escape(user_data["description"])
    category = CATEGORY_MAP.get(user_data["category"])

    await state.update_data(price=price)
    await state.set_state(AdminNewServiceState.confirm)

    await message.answer(
        text=f"✅ <b>Все параметры новой услуги успешно собраны!</b>\n\n"
             f"Пожалуйста, внимательно проверь итоговую карточку "
             f"сервиса перед тем, как бот добавит её в базу данных.\n\n"
             f"<b>Итоговые параметры новой услуги:</b>\n\n"
             f"<b>• Название:</b> {name}\n"
             f"<b>• Описание:</b> {description}\n"
             f"<b>• Категория:</b> {category}\n"
             f"<b>• Стоимость:</b> {price}\n\n"
             f"👇 Всё верно? Подтверди добавление услуги:",
        reply_markup=confirm_add_service_kb
    )


@admin_router.callback_query(AdminNewServiceState.confirm, F.data == "confirm_adding_service")
async def confirm_adding_service(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    name = escape(user_data["name"])

    service_repo = ServiceRepository(session)
    service_id = await service_repo.add_service(
        service_name=user_data["name"],
        description=user_data["description"],
        price=user_data["price"],
        category_code=user_data["category"],
    )
    if service_id is None:
        await callback.message.edit_text(
            text="😔 <b>Не удалось добавить услугу</b>\n\n"
                 "Возможно, услуга с таким названием уже появилась в базе "
                 "или выбранная категория больше недоступна.\n\n"
                 "Попробуй добавить услугу заново.",
            reply_markup=back_to_admin_menu_or_services_kb
        )
        await state.clear()
        await callback.answer()
        return

    await state.clear()
    await callback.message.edit_text(
        text=f"🎉 Услуга {name} успешно создана!",
        reply_markup=back_to_admin_menu_or_services_kb
    )
    await callback.answer()


@admin_router.callback_query(AdminNewServiceState.confirm, F.data == "cancel_adding_service")
async def cancel_adding_service(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        text="🛑 <b>Процесс создания новой услуги полностью отменен.</b>",
        reply_markup=back_to_admin_menu_or_services_kb
    )
    await callback.answer()


@admin_router.callback_query(F.data == "barbers")
async def show_barbers_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        text="⚙️ <b>Здесь ты можешь изменить данные уже существующих барберов или добавить новых.</b>\n\n"
             "👇 Выбери интересующее тебя действие",
        reply_markup=barbers_menu_kb
    )
    await callback.answer()


@admin_router.callback_query(F.data == "change_barber")
async def get_barbers_for_changing(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    barber_repo = BarberRepository(session)
    barbers = await barber_repo.get_all_barbers()
    if not barbers:
        await callback.message.edit_text(
            text="😔 <b>На данный момент в базе нет барберов, которых ты бы мог изменить.</b>\n\n"
                 "Так как база пуста, ты можешь создать нового барбера или перейти в главное меню.\n\n"
                 "👇 Выбери интересующее тебя действие:",
            reply_markup=back_to_barbers_kb
        )
        await callback.answer()
        return

    await state.set_state(AdminChangeBarberState.choosing_barber)

    text_lines = ["💈 <b>Все барберы, которые есть в базе:</b>\n\n"]
    for barber in barbers:
        barber_name = escape(barber.name)
        barber_available = 'доступен' if barber.is_available else 'недоступен'
        text_lines.append(f"👤<b>{barber_name}:</b> {barber_available}\n")

    await callback.message.edit_text(
        text="".join(text_lines),
        reply_markup=get_all_barbers_kb(barbers)
    )
    await callback.answer()


@admin_router.callback_query(
    StateFilter(
        AdminChangeBarberState.choosing_barber,
        AdminChangeBarberState.waiting_for_value,
        AdminChangeBarberState.choosing_available,
        AdminChangeBarberState.choosing_field,
        AdminChangeBarberState.dismissing_barber,
    ),
    F.data.startswith("admin_barber:")
)
async def choosing_field_for_barber(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    barber_id = int(callback.data.split(":")[1])

    barber_repo = BarberRepository(session)
    barber_data = await barber_repo.get_barber_by_id(barber_id)

    if not barber_data:
        await state.clear()
        await callback.message.edit_text(
            text='😔 <b>Такого барбера не существует или его удалили.</b>',
            reply_markup=back_to_barbers_or_admin_menu_kb
        )
        await callback.answer()
        return

    barber_available = 'доступен' if barber_data.is_available else 'недоступен'
    barber_name = escape(barber_data.name)
    barber_description = escape(barber_data.description) or "—"
    barber_number = escape(barber_data.number)

    today = today_local()
    pattern = await barber_repo.get_active_pattern(barber_id, today)
    if pattern:
        pattern_text = (
            f"График: {pattern.work_days}/{pattern.off_days}\n"
            f"• Часы: {pattern.start_time.strftime('%H:%M')} - {pattern.end_time.strftime('%H:%M')}\n"
        )

    else:
        pattern_text = (
            f"График и рабочие часы не заданы\n"
        )

    is_working_today, change_date = await get_status_change(barber_repo, barber_id, today)
    work_status_text = ("🟢 Сегодня работает" if is_working_today else "🏖 Сегодня выходной")
    if change_date:
        change_text = ("завтра" if change_date == today + timedelta(days=1) else f"с {change_date:%d.%m}")
        work_status_text += (f", выходной {change_text}" if is_working_today else f", выходит {change_text}")

    await state.update_data(barber_id=barber_id, dismissal_date=None)
    await state.set_state(AdminChangeBarberState.choosing_field)

    await callback.message.edit_text(
        text=f"🧔 <b>Настройки профиля барбера</b>\n\n"
             f"Ты перешёл в меню управления данными сотрудника. "
             f"Ниже указана текущая информация о мастере, "
             f"которая сохранена в системе.\n\n"
             f"<b>Текущий профиль мастера:</b>\n"
             f"<b>• Имя:</b> {barber_name}\n"
             f"<b>• Описание:</b> {barber_description}\n"
             f"<b>• Телефон:</b> {barber_number}\n"
             f"<b>• Доступность для записи:</b> {barber_available}\n"
             f"<b>• {pattern_text}</b>"
             f"<b>• {work_status_text}</b>\n\n"
             f"👇 <b>Выбери критерий, который необходимо изменить:</b>",
        reply_markup=get_field_for_barber_kb(barber_id)
    )
    await callback.answer()

async def _get_dismissal_appointments(
    appointment_repo: AppointmentRepository, barber_id: int, dismissal_date: date, *, for_update: bool = False
) -> list[Appointment]:
    appointments = await appointment_repo.get_barber_appointments_from_date(
        barber_id, dismissal_date, for_update=for_update
    )
    current_time = now_local()
    return [appointment for appointment in appointments if appointment.appointment_date >= current_time]


async def _show_dismissal_appointments(
    callback: CallbackQuery, state: FSMContext, barber_id: int, dismissal_date: date,
    appointments: list[Appointment], use_today: bool
) -> None:
    text_lines = ["❌ <b>Увольнение барбера</b>\n"]
    if use_today:
        text_lines.append(
            "По графику не удалось определить последний рабочий день. "
            "Мастера можно уволить сегодня."
        )

    text_lines.append(f"Дата увольнения — {dismissal_date:%d.%m.%Y}.")

    if appointments:
        await state.set_state(AdminChangeBarberState.choosing_field)
        text_lines.append("\nПеред увольнением отмени эти записи:")
        for appointment in appointments:
            client_name = (
                escape(appointment.user.full_name)
                if appointment.user
                else "Клиент не указан"
            )
            text_lines.append(
                f"📅 {appointment.appointment_date:%d.%m.%Y} "
                f"🕐 {appointment.appointment_date:%H:%M} — 👤 {client_name}"
            )
        reply_markup = get_dismissal_appointments_kb(barber_id, appointments)
    else:
        await state.set_state(AdminChangeBarberState.dismissing_barber)
        text_lines.append("\nЗаписей для отмены нет.")
        reply_markup = confirm_barber_dismissal_kb(barber_id)

    try:
        await callback.message.edit_text(text="\n".join(text_lines), reply_markup=reply_markup)
    except TelegramBadRequest as error:
        if "message is not modified" not in error.message:
            raise


@admin_router.callback_query(AdminChangeBarberState.choosing_field, F.data.startswith("admin_dismiss_barber:"))
async def show_barber_dismissal(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    barber_id = int(callback.data.split(":", 1)[1])
    today = today_local()
    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_barber_by_id(barber_id)
    if barber is None:
        await callback.answer("Барбер не найден.", show_alert=True)
        return
    if barber.dismissal_date is not None:
        await callback.answer(f"Увольнение уже оформлено с {barber.dismissal_date:%d.%m.%Y}.", show_alert=True)
        return

    dismissal_date = await find_dismissal_date(barber_repo, barber_id, today)
    use_today = dismissal_date is None
    dismissal_date = dismissal_date or today

    await state.update_data(
        barber_id=barber_id,
        dismissal_date=dismissal_date.isoformat(),
        dismissal_uses_today=use_today,
    )
    appointment_repo = AppointmentRepository(session)
    appointments = await _get_dismissal_appointments(appointment_repo, barber_id, dismissal_date)
    await _show_dismissal_appointments(callback, state, barber_id, dismissal_date, appointments, use_today)
    await callback.answer()


@admin_router.callback_query(AdminChangeBarberState.choosing_field, F.data.startswith("admin_dismiss_cancel:"))
async def cancel_dismissal_appointment(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    appointment_id = int(callback.data.split(":", 1)[1])
    data = await state.get_data()
    if not data.get("dismissal_date"):
        await callback.answer("Сначала открой экран увольнения барбера.", show_alert=True)
        return

    barber_id = data["barber_id"]
    dismissal_date = date.fromisoformat(data["dismissal_date"])
    appointment_repo = AppointmentRepository(session)
    appointment = await appointment_repo.get_appointment_by_id(appointment_id, for_update=True)
    if (
        appointment is not None
        and appointment.barber_id == barber_id
        and appointment.status == AppointmentStatus.CONFIRMED
        and appointment.appointment_date.date() >= dismissal_date
        and appointment.appointment_date >= now_local()
    ):
        await callback.answer()
        await _cancel_appointment_and_notify(callback.bot, appointment_repo, appointment)
    else:
        await callback.answer("Эта запись больше не доступна для отмены.")

    appointments = await _get_dismissal_appointments(appointment_repo, barber_id, dismissal_date)
    await _show_dismissal_appointments(
        callback, state, barber_id, dismissal_date, appointments, data["dismissal_uses_today"]
    )


@admin_router.callback_query(AdminChangeBarberState.choosing_field, F.data.startswith("admin_dismiss_cancel_all:"))
async def cancel_all_dismissal_appointments(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    barber_id = int(callback.data.split(":", 1)[1])
    data = await state.get_data()
    if barber_id != data.get("barber_id") or not data.get("dismissal_date"):
        await callback.answer("Сначала открой экран увольнения этого барбера.", show_alert=True)
        return

    dismissal_date = date.fromisoformat(data["dismissal_date"])
    appointment_repo = AppointmentRepository(session)
    appointments = await _get_dismissal_appointments(appointment_repo, barber_id, dismissal_date, for_update=True)
    await callback.answer()
    for appointment in appointments:
        await _cancel_appointment_and_notify(callback.bot, appointment_repo, appointment)

    appointments = await _get_dismissal_appointments(appointment_repo, barber_id, dismissal_date)
    await _show_dismissal_appointments(
        callback, state, barber_id, dismissal_date, appointments, data["dismissal_uses_today"]
    )


@admin_router.callback_query(
    AdminChangeBarberState.dismissing_barber, F.data.startswith("admin_confirm_barber_dismissal:")
)
async def confirm_barber_dismissal(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    barber_id = int(callback.data.split(":", 1)[1])
    data = await state.get_data()
    if barber_id != data.get("barber_id") or not data.get("dismissal_date"):
        await callback.answer("Сначала открой экран увольнения этого барбера.", show_alert=True)
        return

    barber_repo = BarberRepository(session)
    barber = await barber_repo.get_barber_by_id(barber_id, for_update=True)
    if barber is None:
        await callback.answer("Барбер не найден.", show_alert=True)
        return
    if barber.dismissal_date is not None:
        await callback.answer(f"Увольнение уже оформлено с {barber.dismissal_date:%d.%m.%Y}.", show_alert=True)
        return

    dismissal_date = date.fromisoformat(data["dismissal_date"])
    appointment_repo = AppointmentRepository(session)
    appointments = await _get_dismissal_appointments(appointment_repo, barber_id, dismissal_date)
    if appointments:
        await _show_dismissal_appointments(
            callback, state, barber_id, dismissal_date, appointments, data["dismissal_uses_today"]
        )
        await callback.answer("У мастера появились записи для отмены.")
        return

    await barber_repo.schedule_dismissal(barber_id, dismissal_date)
    await state.clear()
    await callback.message.edit_text(
        text=f"✅ Увольнение барбера с {dismissal_date:%d.%m.%Y} оформлено.",
        reply_markup=back_to_barbers_or_admin_menu_kb
    )
    await callback.answer()


FIELD_BARBER_MAP = {
    "name": "Имя",
    "description": "Описание",
    "number": "Телефон",
    "is_available": "Доступность"
}

@admin_router.callback_query(AdminChangeBarberState.choosing_field, F.data.startswith("admin_change_barber:"))
async def new_field_for_barber(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    field_code = callback.data.split(":")[1]
    field = FIELD_BARBER_MAP.get(field_code)
    await state.update_data(field_code=field_code)
    user_data = await state.get_data()
    barber_id = user_data["barber_id"]

    barber_repo = BarberRepository(session)
    barber_data = await barber_repo.get_barber_by_id(barber_id)

    if not barber_data:
        await state.clear()
        await callback.message.edit_text(
            text='😔 <b>Такого барбера не существует или его удалили.</b>',
            reply_markup=back_to_barbers_or_admin_menu_kb
        )
        await callback.answer()
        return

    if field_code == "is_available":
        await state.set_state(AdminChangeBarberState.choosing_available)
        await callback.message.edit_text(
            text=f"✏️ <b>Редактирование доступности барбера</b>\n\n"
                 f"Пожалуйста, выбери новое значение для этого поля.\n\n"
                 f"👇 <b>Выбери новое значение ниже:</b>",
            reply_markup=get_available_barbers_kb
        )
        await callback.answer()
        return

    current_value = escape(getattr(barber_data, field_code))
    await state.set_state(AdminChangeBarberState.waiting_for_value)

    await callback.message.edit_text(
        text=f"✏️ <b>Редактирование параметра барбера</b>\n\n"
             f"<b>Ты выбрал изменение параметра:</b> {field}.\n"
             f"<b>Текущее значение в системе:</b> {current_value}.\n\n"
             f"Пожалуйста, отправь в ответном сообщении новое значение для этого поля. "
             f"Бот автоматически проверит формат и обновит данные в базе.\n\n"
             f"👇 <b>Введи новое значение ниже:</b>",
        reply_markup=back_to_barbers_field_kb(barber_id)
    )
    await callback.answer()


VALUE_MAX_LENGTH = {
    "name": 128,
    "description": 256,
    "number": 32,
}


@admin_router.message(AdminChangeBarberState.waiting_for_value, F.text)
async def get_new_field_for_barber(message: Message, state: FSMContext, session: AsyncSession):
    value = message.text.strip()
    user_data = await state.get_data()

    if not value:
        await message.answer(
            text="😔 Значение не может быть пустым. Отправь его ещё раз:",
            reply_markup=back_to_barbers_field_kb(user_data["barber_id"])
        )
        return

    field_code = user_data["field_code"]
    max_length = VALUE_MAX_LENGTH.get(field_code)

    if max_length and len(value) > max_length:
        await message.answer(
            f"😔 Слишком длинно: {len(value)} символов, а можно не больше {max_length}.\n"
            f"Сократи и отправь ещё раз:"
        )
        return

    if field_code == "number" and not value.removeprefix("+").isdigit():
        await message.answer(
            "😔 Номер телефона должен состоять только из цифр, в начале можно поставить +.\n"
            "Отправь его ещё раз:"
        )
        return

    barber_repo = BarberRepository(session)
    barber_data = await barber_repo.get_barber_by_id(user_data["barber_id"])

    if not barber_data:
        await state.clear()
        await message.answer(
            text='😔 <b>Такого барбера не существует или его удалили.</b>',
            reply_markup=back_to_barbers_or_admin_menu_kb
        )
        return

    current_value = escape(getattr(barber_data, field_code))
    escape_value = escape(value)
    await state.update_data(new_value=value)
    await state.set_state(AdminChangeBarberState.confirm)

    await message.answer(
        text=f"🔄 <b>Подтверждение смены критерия барбера</b>\n\n"
             f"Пожалуйста, проверь изменения перед сохранением в базу данных.\n\n"
             f"<b>• Было:</b> ❌ {current_value}\n"
             f"<b>• Станет:</b> 🟢 {escape_value}\n\n"
             f"👇 Всё верно? Подтверди действие:",
        reply_markup=confirm_change_barber_kb
    )


@admin_router.callback_query(AdminChangeBarberState.choosing_available,F.data.in_({"available_barber", "not_available_barber"}))
async def make_barber_available_barber(callback: CallbackQuery, state: FSMContext):
    barber_available = callback.data == "available_barber"
    await state.update_data(new_value=barber_available)

    await state.set_state(AdminChangeBarberState.confirm)
    availability_text = "доступен" if barber_available else "недоступен"

    await callback.message.edit_text(
        text=f"✏️ <b>Барбер будет {availability_text} для записи!</b>\n\n"
             "👇 Чтобы изменения вступили в силу подтверди изменения кнопкой ниже:",
        reply_markup=confirm_change_barber_kb
    )
    await callback.answer()

@admin_router.callback_query(AdminChangeBarberState.confirm, F.data=="confirm_change_barber")
async def confirm_change_barber(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    barber_id = user_data["barber_id"]
    field_code = user_data["field_code"]
    new_value = user_data["new_value"]

    barber_repo = BarberRepository(session)
    is_updated = await barber_repo.update_barber_field(barber_id, field_code, new_value)

    if not is_updated:
        await state.set_state(AdminChangeBarberState.waiting_for_value)
        await callback.message.edit_text(
            text="😔 <b>Такой телефон уже есть у другого барбера.</b>\n\n"
                 "👇 Отправь другой номер:",
            reply_markup=back_to_barbers_field_kb(barber_id)
        )
        await callback.answer()
        return

    barber_data = await barber_repo.get_barber_by_id(barber_id)
    if not barber_data:
        await state.clear()
        await callback.message.edit_text(
            text="😔 <b>Такого барбера не существует или его удалили.</b>",
            reply_markup=back_to_barbers_or_admin_menu_kb
        )
        await callback.answer()
        return

    name_barber = escape(barber_data.name)

    await callback.message.edit_text(
        text=f"🎉 <b>Данные барбера {name_barber} успешно изменены!</b>",
        reply_markup=back_to_barbers_or_admin_menu_kb
    )
    await state.clear()
    await callback.answer()

@admin_router.callback_query(AdminChangeBarberState.confirm, F.data=="cancel_change_barber")
async def cancel_change_barber(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        text="🛑 <b>Изменения отменены</b>\n\n"
             "Прежние параметры барбера сохранены без изменений.",
        reply_markup=back_to_barbers_or_admin_menu_kb
    )
    await callback.answer()

@admin_router.callback_query(F.data=="add_new_barber")
async def make_new_barber(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminNewBarberState.waiting_for_name)

    await callback.message.edit_text(
        text="🆕 <b>Добавление нового барбера:</b>\n\n"
             "Ты начал процесс регистрации нового мастера в системе барбершопа."
             " Пожалуйста, отправь в ответном сообщении имя сотрудника. "
             "Оно будет отображаться клиентам в меню выбора мастеров при онлайн-записи.\n\n"
             "<b>Пример:</b> Алекс (не более 128 символов)\n\n"
             "👇 <b>Введи имя нового барбера:</b>",
        reply_markup=back_to_all_barbers_or_admin_menu_kb
    )
    await callback.answer()

@admin_router.message(AdminNewBarberState.waiting_for_name, F.text)
async def waiting_name_for_new_barber(message: Message, state: FSMContext):
    name = message.text.strip()
    if not name:
        await message.answer(
            text="😔 Значение не может быть пустым. Отправь его ещё раз:"
        )
        return

    max_length = VALUE_MAX_LENGTH.get('name')

    if max_length and len(name) > max_length:
        await message.answer(
            text=f"😔 Слишком длинно: {len(name)} символов, а можно не больше {max_length}.\n"
                 f"Сократи и отправь ещё раз:"
        )
        return
    await state.update_data(name=name)
    await state.set_state(AdminNewBarberState.waiting_for_phone)

    await message.answer(
        text="✏️ <b>Имя мастера успешно принято!</b>\n\n"
             "Следующий шаг — привязка контактных данных сотрудника к системе."
             " Пожалуйста, отправь в ответном сообщении номер телефона этого барбера.\n\n"
             "Пример ввода: +79991234567 (не более 32 символов)\n\n"
             "👇 <b>Введи номер телефона барбера:</b>",
        reply_markup=back_to_make_new_barber_kb
    )

@admin_router.message(AdminNewBarberState.waiting_for_phone, F.text)
async def waiting_phone_for_new_barber(message: Message, state: FSMContext, session: AsyncSession):
    number = message.text.strip()

    if not number:
        await message.answer(
            text="😔 Значение не может быть пустым. Отправь его ещё раз:"
        )
        return

    if not number.removeprefix("+").isdigit():
        await message.answer(
            text="😔 Значение может состоять только из цифр и знака +. Отправь значение ещё раз:"
        )
        return

    max_length = VALUE_MAX_LENGTH.get('number')
    if max_length and len(number) > max_length:
        await message.answer(
            text=f"😔 Слишком длинно: {len(number)} символов, а можно не больше {max_length}.\n"
                 f"Сократи и отправь ещё раз:"
        )
        return

    barber_repo = BarberRepository(session)
    is_taken = await barber_repo.is_phone_taken(number)

    if is_taken:
        await message.answer(
            text="😔 Этот телефон уже существует в базе у другого барбера, проверь данные и отправь значение еще раз:"
        )
        return

    await state.update_data(number=number)
    await state.set_state(AdminNewBarberState.waiting_for_description)

    await message.answer(
        text="✏️ <b>Контактные данные сохранены!</b>\n\n"
             "Теперь необходимо добавить описание для мастера. "
             "Пожалуйста, отправь в ответном сообщении краткое описание для этого барбера.\n\n"
             "Пример: Эксперт в классических стрижках и бритье опасной бритвой(не более 256 символов).\n\n"
             "👇 <b>Введи описание для нового барбера:</b>",
        reply_markup=back_to_make_new_barber_kb
    )

@admin_router.message(AdminNewBarberState.waiting_for_description, F.text)
async def waiting_description_for_new_barber(message: Message, state: FSMContext):
    description = message.text.strip()
    if not description:
        await message.answer(
            text="😔 Значение не может быть пустым. Отправь его ещё раз:"
        )
        return

    max_length = VALUE_MAX_LENGTH.get('description')
    if max_length and len(description) > max_length:
        await message.answer(
            text=f"😔 Слишком длинно: {len(description)} символов, а можно не больше {max_length}.\n"
                 f"Сократи и отправь ещё раз:"
        )
        return

    user_data = await state.get_data()
    name = escape(user_data.get('name'))
    number = user_data.get('number')
    escape_description = escape(description)
    await state.update_data(description=description)
    await state.set_state(AdminNewBarberState.confirm)

    await message.answer(
        text="🆕 <b>Добавление нового барбера</b>\n\n"
             "Все параметры профиля нового мастера успешно собраны!\n"
             "Пожалуйста, проверь корректность введенных данных.\n\n"
             "<b>Итоговый профиль нового барбера:</b>\n"
             f"<b>• Имя:</b> {name}\n"
             f"<b>• Номер телефона:</b> {number}\n"
             f"<b>• Описание:</b> {escape_description}\n",
        reply_markup=confirm_adding_new_barber_kb
    )

@admin_router.callback_query(AdminNewBarberState.confirm, F.data=="confirm_add_barber")
async def confirm_add_new_barber(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()
    name = user_data.get('name')
    phone = user_data.get('number')
    description = user_data.get('description')

    token = secrets.token_urlsafe(16)

    barber_repo = BarberRepository(session)
    barber_id  = await barber_repo.add_new_barber(name, phone, description, token)

    if barber_id is None:
        await callback.message.edit_text(
            text="😔 Не удалось добавить барбера. Возможно, барбер с таким номером уже есть. Попробуй ещё раз",
            reply_markup=back_to_admin_menu_kb
        )
        await state.clear()
        await callback.answer()
        return

    link = await create_start_link(callback.bot, token)

    await callback.message.edit_text(
        text="🎉 Барбер добавлен!\n\n"
             "Чтобы мастер получил доступ, отправь ему эту ссылку, она одноразовая!\n"
             f'🔗 <a href="{link}">Ссылка для привязки</a>',
        reply_markup=back_to_admin_menu_kb
    )
    await state.clear()
    await callback.answer()

@admin_router.callback_query(AdminNewBarberState.confirm, F.data=="cancel_add_barber")
async def cancel_adding_barber(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        text="🛑 Добавление барбера отменено\n\n",
        reply_markup=back_to_admin_menu_kb
    )
    await callback.answer()

@admin_router.callback_query(F.data=="weekend_requests")
async def check_weekend_requests(callback: CallbackQuery, session: AsyncSession):
    barber_repo = BarberRepository(session)
    weekend_requests = await barber_repo.get_weekend_requests()


    if not weekend_requests:
        await callback.message.edit_text(
            text="😔 <b>На данный момент в базе нет заявок на выходной.</b>",
            reply_markup=back_to_admin_menu_kb
        )
        await callback.answer()
        return

    text_lines = ["📅 <b>Все заявки на выходные, которые есть в базе:</b>\n\n"]
    names_barbers = {}
    for request in weekend_requests:
        barber = await barber_repo.get_barber_by_id(request.barber_id)

        if barber is None:
            continue

        barber_name = escape(barber.name)
        names_barbers[request.id] = barber.name
        request_date = request.date.strftime('%d.%m.%Y')
        text_lines.append(f"👤 {barber_name}: заявка на {request_date}")

    await callback.message.edit_text(
        text="\n".join(text_lines),
        reply_markup=choose_request_kb(weekend_requests, names_barbers)
    )
    await callback.answer()

@admin_router.callback_query(F.data.startswith("change_request:"))
async def change_request(callback: CallbackQuery, session: AsyncSession):
    request_id = int(callback.data.split(":")[1])

    barber_repo = BarberRepository(session)
    request_data = await barber_repo.get_request_for_id(request_id)

    if request_data is None:
        await callback.message.edit_text(
            text="😔 <b>Данная заявка недоступна для обработки, возможно ее обработали или удалили</b>",
            reply_markup=back_to_admin_menu_kb
        )
        await callback.answer()
        return

    barber = await barber_repo.get_barber_by_id(request_data.barber_id)

    if barber is None:
        await callback.message.edit_text(
            text="😔 <b>Барбер отправивший заявку был удален из системы</b>",
            reply_markup=back_to_admin_menu_kb
        )
        await callback.answer()
        return

    if request_data.request_status != RequestStatus.PENDING:
        await callback.message.edit_text(
            text="😔 <b>Заявка уже обработана</b>",
            reply_markup=back_to_admin_menu_kb
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        text="📊 <b>Рассмотрение заявки на выходной</b>\n\n"
             "Внимательно проверь параметры запроса от сотрудника перед принятием решения."
             " Нажатие кнопки автоматически изменит рабочий график мастера в системе и базе данных.\n\n"
             "✨ <b>Детали заявки:</b>\n"
             f"<b>• Мастер: {escape(barber.name)}</b>\n"
             f"<b>• Дата выходного: {request_data.date.strftime('%d.%m.%Y')}</b>\n"
             f"<b>• Причина запроса: {request_data.reason_weekend or '—'}</b>\n\n"
             f"👇 Прими решение по заявке мастера:",
        reply_markup=confirm_or_cancel_request_kb(request_id)
    )
    await callback.answer()

@admin_router.callback_query(F.data == "make_schedule")
async def choose_barber_for_schedule(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    await state.set_state(AdminScheduleState.choosing_barber)

    barber_repo = BarberRepository(session)
    all_barbers = await barber_repo.get_all_barbers()

    if not all_barbers:
        await callback.message.edit_text(
            text="😔 <b>На данный момент в базе нет барберов</b>",
            reply_markup=back_to_barbers_kb
        )
        await callback.answer()
        return

    text_lines = ["📆 <b>Выбери интересующего барбера, чтобы задать ему график</b>\n\n"]
    for barber in all_barbers:
        name = escape(barber.name)
        text_lines.append(f"👤 <b>{name}</b>\n")

    await callback.message.edit_text(
        text="".join(text_lines),
        reply_markup=get_barbers_for_schedule(all_barbers)
    )
    await callback.answer()

@admin_router.callback_query(
    StateFilter(
        AdminScheduleState.choosing_barber,
        AdminScheduleState.waiting_for_work_days_and_days_off,
        AdminChangeBarberState.choosing_field
    )
    , F.data.startswith("make_schedule_for:"))
async def process_barber_for_schedule(callback: CallbackQuery, state: FSMContext):
    barber_id = int(callback.data.split(":")[1])
    await state.update_data(barber_id=barber_id)

    await state.set_state(AdminScheduleState.choosing_template)
    await callback.message.edit_text(
        text="🗓 <b>Выбор графика:</b>\n\n"
             "В этом меню ты можешь выбрать график для барбера из "
             "предложенных вариантов или сделать свой.\n\n"
             "👇 <b>Выбери подходящий вариант:</b>",
        reply_markup=choose_schedule_kb
    )
    await callback.answer()

@admin_router.callback_query(AdminScheduleState.choosing_template, F.data == "make_new_template")
async def process_making_new_schedule(callback: CallbackQuery, state: FSMContext):
    user_data = await state.get_data()
    barber_id = user_data["barber_id"]

    await state.set_state(AdminScheduleState.waiting_for_work_days_and_days_off)
    await callback.message.edit_text(
        text="✏️ <b>Создание персонального графика</b>\n\n"
             "Для создания персонального графика необходимо указать рабочие дни и выходные. "
             "Отправь график в формате <b>N/M</b>, где N — рабочие дни подряд, M — выходные дни. "
             "Каждое значение от 1 до 14.\n\n"
             "Пример: <code>4/3</code>",
        reply_markup=back_to_schedule_templates_kb(barber_id)
    )
    await callback.answer()

@admin_router.message(AdminScheduleState.waiting_for_work_days_and_days_off, F.text)
async def waiting_value_for_making_schedule(message: Message, state: FSMContext):
    new_template = message.text.strip()
    user_data = await state.get_data()
    barber_id = user_data["barber_id"]

    if not new_template:
        await message.answer(
            text="😔 Значение не может быть пустым. Отправь его ещё раз:",
            reply_markup=back_to_schedule_templates_kb(barber_id)
        )
        return

    parts = new_template.split("/")

    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        await message.answer(
            text="😔 Неверный формат. Отправь график в формате <b>N/M</b>, например: <code>4/3</code>",
            reply_markup=back_to_schedule_templates_kb(barber_id)
        )
        return

    work_days = int(parts[0])
    off_days = int(parts[1])

    if not 1 <= work_days <= 14 or not 1 <= off_days <= 14:
        await message.answer(
            text="😔 Рабочие и выходные дни должны быть от 1 до 14. Отправь график ещё раз:",
            reply_markup=back_to_schedule_templates_kb(barber_id)
        )
        return

    await state.update_data(
        work_days=work_days,
        off_days=off_days,
        selected_template=f"{work_days}/{off_days}"
    )
    await state.set_state(AdminScheduleState.choosing_start_date)

    await message.answer(
        text="📅 <b>Выбор даты начала графика</b>",
        reply_markup=get_schedule_dates_kb()
    )

@admin_router.callback_query(StateFilter(AdminScheduleState.choosing_template, AdminScheduleState.choosing_hours), F.data.startswith("choose_schedule:"))
async def process_making_schedule(callback: CallbackQuery, state: FSMContext):
    selected_template = callback.data.split(":")[1]
    work_days = int(selected_template.split("/")[0])
    off_days = int(selected_template.split("/")[1])

    await state.update_data(work_days=work_days, off_days=off_days, selected_template=selected_template)
    await state.set_state(AdminScheduleState.choosing_start_date)

    await callback.message.edit_text(
        text="📅 <b>Выбор даты начала графика</b>",
        reply_markup=get_schedule_dates_kb()
    )
    await callback.answer()

@admin_router.callback_query(AdminScheduleState.choosing_start_date, F.data.startswith("schedule_page:"))
async def paginate_start_dates(callback: CallbackQuery):
    page = int(callback.data.split(":")[1])
    await callback.message.edit_reply_markup(reply_markup=get_schedule_dates_kb(page))
    await callback.answer()


@admin_router.callback_query(AdminScheduleState.choosing_start_date, F.data == "back_to_templates")
async def back_to_templates(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminScheduleState.choosing_template)
    await callback.message.edit_text(
        text="ℹ️ <b>Выбор графика:</b>\n\n"
             "В этом меню ты можешь выбрать график для барбера из "
             "предложенных вариантов или сделать свой.\n\n"
             "👇 <b>Выбери подходящий вариант:</b>",
        reply_markup=choose_schedule_kb
    )
    await callback.answer()

@admin_router.callback_query(StateFilter(AdminScheduleState.choosing_start_date, AdminScheduleState.choosing_hours, AdminScheduleState.choosing_start_time_and_end_time), F.data.startswith("schedule_date:"))
async def choosing_work_time(callback: CallbackQuery, state: FSMContext):
    start_date = callback.data.split(":")[1]
    user_data = await state.get_data()
    selected_template = user_data["selected_template"]
    await state.update_data(start_date=start_date)

    await state.set_state(AdminScheduleState.choosing_hours)
    await callback.message.edit_text(
        text="⏰ <b>Выбор времени:</b>\n\n"
             "Выбери рабочии часы для мастера, ты можешь выбрать часы "
             "работы мастера как часы работы барбершопа или задать свое время.\n\n"
             "👇 <b>Выбери подходящий вариант:</b>",
        reply_markup=choose_work_time_kb(selected_template)
    )
    await callback.answer()

@admin_router.callback_query(AdminScheduleState.choosing_hours, F.data=="make_new_work_time")
async def make_new_work_time(callback: CallbackQuery, state: FSMContext):
    user_data = await state.get_data()
    start_date = user_data["start_date"]

    await state.set_state(AdminScheduleState.choosing_start_time_and_end_time)
    await callback.message.edit_text(
        text="✏️ <b>Создание рабочих часов</b>\n\n"
             "Введите рабочие часы сотрудника в формате: «10:00-22:00». "
             "Ввод не должен содержать пробелы и лишние знаки.\n\n"
             "👇 <b>Введите подходящий вариант:</b>",
        reply_markup=back_to_choose_work_time_kb(start_date)
    )
    await callback.answer()

@admin_router.message(AdminScheduleState.choosing_start_time_and_end_time, F.text)
async def waiting_value_for_making_new_work_time(message: Message, state: FSMContext, session: AsyncSession):
    work_time = message.text.strip()
    user_data = await state.get_data()
    start_date = user_data["start_date"]

    parts = work_time.split("-")

    if len(parts) != 2:
        await message.answer(
            text="😔 Неверный формат. Отправь рабочие часы в формате <b>10:00-22:00</b>:",
            reply_markup=back_to_choose_work_time_kb(start_date)
        )
        return

    try:
        start_time_value = time.fromisoformat(parts[0].strip())
        end_time_value = time.fromisoformat(parts[1].strip())
    except ValueError:
        await message.answer(
            text="😔 Неверный формат. Отправь рабочие часы в формате <b>10:00-22:00</b>:",
            reply_markup=back_to_choose_work_time_kb(start_date)
        )
        return

    if start_time_value.minute != 0 or end_time_value.minute != 0 or start_time_value.second != 0 or end_time_value.second != 0:
        await message.answer(
            text="😔 Время должно быть в целых часах, например <b>11:00-20:00</b>. Отправь ещё раз:",
            reply_markup=back_to_choose_work_time_kb(start_date)
        )
        return

    if start_time_value >= end_time_value:
        await message.answer(
            text="😔 Время начала должно быть раньше времени окончания. Отправь ещё раз:",
            reply_markup=back_to_choose_work_time_kb(start_date)
        )
        return

    if start_time_value < SHOP_OPEN_TIME or end_time_value > SHOP_CLOSE_TIME:
        await message.answer(
            text=f"😔 Рабочие часы должны быть в пределах работы барбершопа: "
                 f"<b>{SHOP_OPEN_TIME:%H:%M}-{SHOP_CLOSE_TIME:%H:%M}</b>. Отправь ещё раз:",
            reply_markup=back_to_choose_work_time_kb(start_date)
        )
        return

    start_time = start_time_value.strftime("%H:%M")
    end_time = end_time_value.strftime("%H:%M")

    await state.update_data(start_time=start_time, end_time=end_time)

    work_days = user_data["work_days"]
    off_days = user_data["off_days"]
    barber_id = user_data["barber_id"]

    barber_repo = BarberRepository(session)
    barber_data = await barber_repo.get_barber_by_id(barber_id)

    if barber_data is None:
        await message.answer(
            text="😔 <b>Такого барбера не существует или его удалили.</b>",
            reply_markup=back_to_barbers_kb
        )
        await state.clear()
        return

    barber_name = escape(barber_data.name)
    start_date_text = date.fromisoformat(start_date).strftime("%d.%m.%Y")

    await state.set_state(AdminScheduleState.confirm)
    await message.answer(
        text="📝 <b>Подтверждение изменений</b>\n\n"
             "Перед тем как привязать график, убедись, "
             "что все данные введены корректно:\n\n"
             f"👤 <b>Барбер:</b> {barber_name}\n"
             f"📅 <b>График:</b> {work_days}/{off_days}\n"
             f"🕐 <b>Рабочие часы:</b> {start_time}-{end_time}\n"
             f"🗓 <b>Дата начала графика:</b> {start_date_text}\n\n"
             f"👇 <b>Выбери подходящий вариант:</b>",
        reply_markup=confirm_make_schedule_kb
    )

@admin_router.callback_query(AdminScheduleState.choosing_hours, F.data == "barbershop_work_time")
async def barbershop_work_time(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    start_time = SHOP_OPEN_TIME.strftime("%H:%M")
    end_time = SHOP_CLOSE_TIME.strftime("%H:%M")

    await state.update_data(start_time=start_time, end_time=end_time)

    user_data = await state.get_data()
    work_days = user_data["work_days"]
    off_days = user_data["off_days"]
    barber_id = user_data["barber_id"]
    start_date = user_data["start_date"]

    barber_repo = BarberRepository(session)
    barber_data = await barber_repo.get_barber_by_id(barber_id)

    if barber_data is None:
        await callback.message.edit_text(
            text="😔 <b>Такого барбера не существует или его удалили.</b>",
            reply_markup=back_to_barbers_kb
        )
        await state.clear()
        await callback.answer()
        return

    barber_name = escape(barber_data.name)
    start_date_text = date.fromisoformat(start_date).strftime('%d.%m.%Y')

    await state.set_state(AdminScheduleState.confirm)
    await callback.message.edit_text(
        text="📝 <b>Подтверждение изменений</b>\n\n"
             "Перед тем как привязать график, убедись, "
             "что все данные введены корректно:\n\n"
             f"👤 <b>Барбер:</b> {barber_name}\n"
             f"📅 <b>График:</b> {work_days}/{off_days}\n"
             f"🕐 <b>Рабочие часы:</b> {start_time}-{end_time}\n"
             f"🗓 <b>Дата начала графика:</b> {start_date_text}\n\n"
             f"👇 <b>Выбери подходящий вариант:</b>",
        reply_markup=confirm_make_schedule_kb
    )
    await callback.answer()

@admin_router.callback_query(AdminScheduleState.confirm, F.data == "confirm_schedule")
async def confirm_adding_schedule(callback: CallbackQuery, state: FSMContext, session: AsyncSession):
    user_data = await state.get_data()

    barber_id = user_data["barber_id"]
    work_days = user_data["work_days"]
    off_days = user_data["off_days"]
    start_date = date.fromisoformat(user_data["start_date"])
    start_time = time.fromisoformat(user_data["start_time"])
    end_time = time.fromisoformat(user_data["end_time"])
    selected_template = user_data.get("selected_template")

    if selected_template == "5/2":
        start_date = start_date - timedelta(days=start_date.weekday())

    barber_repo = BarberRepository(session)
    await barber_repo.save_shift_pattern(barber_id, start_date, work_days, off_days, start_time, end_time)

    text_lines = ["✅ График успешно сохранён!\n\n"]
    text_lines.append(f"<b>График:</b> {work_days}/{off_days}\n")
    text_lines.append(f"<b>Часы работы:</b> {start_time:%H:%M}-{end_time:%H:%M}\n")
    text_lines.append(f"<b>Дата начала:</b> {start_date:%d.%m.%Y}\n\n")

    kept_dates = await keep_booked_days_working(barber_repo, barber_id, start_date)
    if kept_dates:
        dates_str = ", ".join(kept_date.strftime("%d.%m") for kept_date in kept_dates)
        text_lines.append(f"⚠️ Внимание, эти даты {dates_str} остались рабочими, потому что на них уже есть записи.\n\n")

    if selected_template == "5/2":
        text_lines.append("⚠️ Обрати внимание, что при графике 5/2 дата начала работы графика сдвигается на понедельник.")

    await callback.message.edit_text(
        text="".join(text_lines),
        reply_markup=back_to_admin_menu_kb
    )
    await state.clear()
    await callback.answer()

@admin_router.callback_query(AdminScheduleState.confirm, F.data == "cancel_schedule")
async def cancel_adding_schedule(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        text="<b>🛑 Добавление графика отменено</b>",
        reply_markup=back_to_admin_menu_kb
    )
    await callback.answer()
