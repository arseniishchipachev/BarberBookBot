from datetime import timedelta, date

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.dto import BarberDTO
from database.models import AppointmentStatus, Appointment
from database.repository import AppointmentRepository
from keyboards.common import RU_WEEKDAYS
from utils.clock import now_local
from utils.clock import today_local

admin_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🗓 Календарь записей", callback_data="admin_slots_today"),
            InlineKeyboardButton(text="⚙️ Услуги", callback_data="services"),
        ],
        [
            InlineKeyboardButton(text="🧔 Мастера", callback_data="barbers"),
            InlineKeyboardButton(text="🏖 Заявки на выходные", callback_data="weekend_requests"),
        ],
        [
            InlineKeyboardButton(text="👤 Режим клиента", callback_data="to_main_menu"),
        ]
    ]
)

def admin_weekend_request_kb(weekend_request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Одобрить заявку", callback_data=f"confirm_weekend_for_barber:{weekend_request_id}"),
                InlineKeyboardButton(text="❌ Отклонить заявку", callback_data=f"cancel_weekend_for_barber:{weekend_request_id}")
            ]
        ]
    )

def slots_today_kb(appointments: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for app in appointments:
        if app.appointment_date < now_local():
            continue

        time_str = app.appointment_date.strftime("%H:%M")

        if app.status == AppointmentStatus.BLOCKED:
            text = f"🔓 Снять {time_str} - {app.barber.full_name}"
        else:
            text = f"❌ {time_str} - {app.barber.full_name}"

        builder.row(
            InlineKeyboardButton(
                text=text,
                callback_data=f"admin_cancel:{app.id}"
            )
        )

    builder.row(InlineKeyboardButton(text="⬅️ К календарю", callback_data="admin_slots_today"))
    builder.row(InlineKeyboardButton(text="⚙️ Меню администратора", callback_data="admin_menu"))
    return builder.as_markup()


services_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🛠 Изменить", callback_data="change_service"),
            InlineKeyboardButton(text="⚒️ Добавить", callback_data="new_service"),
        ],
        [
            InlineKeyboardButton(text='⬅️ Назад', callback_data="admin_menu"),
        ]
    ]
)

add_service_or_back_to_admin_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⚒️ Добавить", callback_data="new_service"),
            InlineKeyboardButton(text='⬅️ Назад', callback_data="admin_menu"),
        ]
    ]
)

def get_service_kb(services: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for service in services:
        builder.row(
            InlineKeyboardButton(
                text=f"🛠 {service.service_name}",callback_data=f"admin_service:{service.id}"
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data="services"
        )
    )
    return builder.as_markup()

back_to_choose_service_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text='⬅️ Назад', callback_data="change_service"),
        ]
    ]
)

def get_field_kb(service_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Название", callback_data="admin_choosing_field:service_name"),
                InlineKeyboardButton(text="Категория", callback_data="admin_choosing_field:category")
            ],
            [
                InlineKeyboardButton(text="Стоимость", callback_data="admin_choosing_field:price"),
                InlineKeyboardButton(text="Описание", callback_data="admin_choosing_field:description")
            ],
            [
                InlineKeyboardButton(text="❌ Удалить услугу", callback_data=f"admin_delete_service:{service_id}")
            ],
            [
                InlineKeyboardButton(text="⬅️ Назад", callback_data="change_service")
            ]
        ]
    )

def get_new_category_kb(service_id: int) -> InlineKeyboardMarkup:
    buttons =[
        [
            InlineKeyboardButton(text="✂️ Волосы", callback_data="new_category:haircut"),
            InlineKeyboardButton(text="🧔 Борода", callback_data="new_category:beard"),
        ],
        [
            InlineKeyboardButton(text="🧴 Уход и Комплексы", callback_data="new_category:category_care_packages")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_service:{service_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def back_to_field_for_service_kb(service_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_service:{service_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

confirm_change_service_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_change_service"),
            InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_change_service"),
        ]
    ]
)

def back_to_choosing_field_for_service_kb(service_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_service:{service_id}"),
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

back_to_admin_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text='⬅️ Меню администратора', callback_data='admin_menu')
        ]
    ]
)

back_to_admin_menu_or_services_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ Назад к услугам", callback_data="services"),
        ],
        [
            InlineKeyboardButton(text="⬅️ Меню администратора", callback_data="admin_menu")
        ]
    ]
)

def get_category_for_new_service_kb() -> InlineKeyboardMarkup:
    buttons =[
        [
            InlineKeyboardButton(text="✂️ Волосы", callback_data="category:haircut"),
            InlineKeyboardButton(text="🧔 Борода", callback_data="category:beard"),
        ],
        [
            InlineKeyboardButton(text="🧴 Уход и Комплексы", callback_data="category:category_care_packages")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"back_to_description")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

back_to_category_services_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_category")
        ]
    ]
)

confirm_add_service_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_adding_service"),
            InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_adding_service"),
        ]
    ]
)

barbers_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🛠 Изменить", callback_data="change_barber"),
            InlineKeyboardButton(text="⚒️ Добавить", callback_data="add_new_barber"),
        ],
        [
            InlineKeyboardButton(text="📅 Назначить график", callback_data="make_schedule")
        ],
        [
            InlineKeyboardButton(text = "⬅️ Панель администратора", callback_data="admin_menu")
        ]
    ]
)

back_to_barbers_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⚒️ Добавить", callback_data="add_new_barber")
        ],
        [
            InlineKeyboardButton(text="⬅️ Меню администратора", callback_data="admin_menu")
        ]
    ]
)

def get_all_barbers_kb(barbers: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for barber in barbers:
        builder.row(
            InlineKeyboardButton(
                text=f"🛠 {barber.name}",
                callback_data=f"admin_barber:{barber.id}"
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data="barbers"
        )
    )
    return builder.as_markup()

back_to_barbers_or_admin_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data="change_barber"),
        ],
        [
            InlineKeyboardButton(text="⬅️ Меню администратора", callback_data="admin_menu")
        ]
    ]
)

def get_field_for_barber_kb(barber_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="🗒 Имя", callback_data="admin_change_barber:name"),
            InlineKeyboardButton(text="🗂 Описание", callback_data="admin_change_barber:description"),
        ],
        [
            InlineKeyboardButton(text="📱 Номер", callback_data="admin_change_barber:number"),
            InlineKeyboardButton(text="🔒 Доступность", callback_data="admin_change_barber:is_available"),
        ],
        [
            InlineKeyboardButton(text="🛠 Изменить график", callback_data=f"make_schedule_for:{barber_id}")
        ],
        [
            InlineKeyboardButton(text="❌ Уволить барбера", callback_data=f"admin_dismiss_barber:{barber_id}")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data="change_barber")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def get_dismissal_appointments_kb(barber_id: int, appointments: list[Appointment]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for app in appointments:
        client_name = app.user.full_name if app.user else "Клиент не указан"
        app_date = app.appointment_date.strftime("%d.%m %H:%M")
        builder.row(
            InlineKeyboardButton(
                text=f"❌ {app_date} — {client_name}",
                callback_data=f"admin_dismiss_cancel:{app.id}"
            )
        )

    builder.row(
        InlineKeyboardButton(
            text=f"❌ Отменить все записи",
            callback_data=f"admin_dismiss_cancel_all:{barber_id}"
        )
    )
    builder.row(
        InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_barber:{barber_id}")
    )
    return builder.as_markup()

def confirm_barber_dismissal_kb(barber_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="❌ Уволить барбера",
                callback_data=f"admin_confirm_barber_dismissal:{barber_id}"
            )],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_barber:{barber_id}")]
        ]
    )

def back_to_barbers_field_kb(barber_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin_barber:{barber_id}")
        ],
        [
            InlineKeyboardButton(text="⬅️ Меню администратора", callback_data="admin_menu")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

get_available_barbers_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🟢 Активен / Работает", callback_data="available_barber"),
        ],
        [
            InlineKeyboardButton(text="🔴 Неактивен / В отпуске", callback_data="not_available_barber")
        ]
    ]
)

confirm_change_barber_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_change_barber"),
        ],
        [
            InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_change_barber"),
        ]
    ]
)

back_to_all_barbers_or_admin_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="️⬅️ Назад", callback_data="barbers"),
        ],
        [
            InlineKeyboardButton(text="⬅️ Меню администратора", callback_data="admin_menu")
        ]
    ]
)

back_to_make_new_barber_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="️⬅️ Назад", callback_data="add_new_barber")
        ],
        [
            InlineKeyboardButton(text="⬅️ Меню администратора", callback_data="admin_menu")
        ]
    ]
)

confirm_adding_new_barber_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_add_barber")
        ],
        [
            InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_add_barber")
        ]
    ]
)

def choose_request_kb(weekend_requests: list, names_barbers: dict[int, str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for request in weekend_requests:
        if request.id not in names_barbers:
            continue

        builder.row(
            InlineKeyboardButton(
                text=f"🛠 {names_barbers[request.id]} — {request.date.strftime('%d.%m.%Y')}",
                callback_data=f"change_request:{request.id}"
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data="admin_menu"
        )
    )
    return builder.as_markup()


def confirm_or_cancel_request_kb(request_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"confirm_weekend_for_barber:{request_id}")
        ],
        [
            InlineKeyboardButton(text="❌ Отклонить", callback_data=f"cancel_weekend_for_barber:{request_id}")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data="weekend_requests")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

back_to_request_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ К заявкам", callback_data="weekend_requests")
        ]
    ]
)

def get_barbers_for_schedule(all_barbers: list[BarberDTO]):
    builder = InlineKeyboardBuilder()

    for barber in all_barbers:
        name = barber.name
        barber_id = barber.id
        builder.row(
            InlineKeyboardButton(
                text=f"👤 {name}",
                callback_data=f"make_schedule_for:{barber_id}"
            )
        )

    builder.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data="barbers"
        )
    )
    return builder.as_markup()

def back_to_schedule_templates_kb(barber_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    builder.row(
        InlineKeyboardButton(
            text="⬅️Назад к выбору шаблонов",
            callback_data=f"make_schedule_for:{barber_id}"
        )
    )

    builder.row(
        InlineKeyboardButton(
            text="⚙️ Меню администратора",
            callback_data="admin_menu"
        )
    )
    return builder.as_markup()

choose_schedule_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="2/2", callback_data="choose_schedule:2/2"),
            InlineKeyboardButton(text="3/3", callback_data="choose_schedule:3/3")
        ],
        [
            InlineKeyboardButton(text="5/2", callback_data="choose_schedule:5/2"),
        ],
        [
            InlineKeyboardButton(text="✏️ Свой вариант", callback_data="make_new_template")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data="make_schedule")
        ]
    ]
)

def get_schedule_dates_kb(week_offset: int = 0, date_prefix="schedule_date", page_prefix="schedule_page", back_callback="back_to_templates") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    today = today_local()
    start_day = today + timedelta(days=week_offset * 7)

    for i in range(7):
        day = start_day + timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")
        day_month = day.strftime("%d.%m")
        weekday = RU_WEEKDAYS[day.weekday()]

        if day == today:
            label = f"Сегодня ({day_month})"
        elif day == today + timedelta(days=1):
            label = f"Завтра ({day_month})"
        else:
            label = f"{day_month} ({weekday})"

        builder.row(
            InlineKeyboardButton(
                text=f"📅 {label}",
                callback_data=f"{date_prefix}:{day_str}",
            )
        )

    nav_buttons = []
    if week_offset > 0:
        nav_buttons.append(
            InlineKeyboardButton(
                text="⬅️ Раньше",
                callback_data=f"{page_prefix}:{week_offset - 1}",
            )
        )
    if week_offset < 4:
        nav_buttons.append(
            InlineKeyboardButton(
                text="Позже ➡️",
                callback_data=f"{page_prefix}:{week_offset + 1}",
            )
        )
    if nav_buttons:
        builder.row(*nav_buttons)

    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data=back_callback))
    if back_callback != "admin_menu":
        builder.row(InlineKeyboardButton(text="⬅️ Панель администратора", callback_data="admin_menu"))
    return builder.as_markup()

def choose_work_time_kb(selected_template: str) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="💈 Как у барбершопа", callback_data="barbershop_work_time")
        ],
        [
            InlineKeyboardButton(text="⏰ Задать время самому", callback_data="make_new_work_time")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"choose_schedule:{selected_template}")
        ]
    ]

    return InlineKeyboardMarkup(inline_keyboard=buttons)

confirm_make_schedule_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_schedule")
        ],
        [
            InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_schedule")
        ]
    ]
)

def back_to_choose_work_time_kb(start_date) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"schedule_date:{start_date}")
        ],
        [
            InlineKeyboardButton(text="⬅️ Меню администратора", callback_data='admin_menu')
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)
