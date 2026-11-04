from xml.sax.saxutils import escape

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from keyboards.barber_kb import back_to_main_menu_kb

main_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✂️ Выбрать услугу", callback_data="show_services"),
            InlineKeyboardButton(text="📅 Мои записи", callback_data="my_bookings"),
        ],
        [
            InlineKeyboardButton(text="🧔 Наши барберы", callback_data="show_team"),
            InlineKeyboardButton(text="📍 Контакты и инфо", callback_data="show_info"),
        ],
        [
            InlineKeyboardButton(text = "⚙️ Панель администратора", callback_data="admin_menu")
        ]
    ]
)

admin_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="📋 Записи на сегодня", callback_data="admin_slots_today"),
            InlineKeyboardButton(text="⚙️ Услуги", callback_data="services"),
        ],
        [
            InlineKeyboardButton(text="🧔 Мастера", callback_data="barbers"),
            InlineKeyboardButton(text="🏖 Заявки на выходные", callback_data="weekend_requests"),
        ],
        [
            InlineKeyboardButton(text="👤 Режим клиента", callback_data="back_to_main_menu"),
        ]
    ]
)

def admin_weekend_request_kb(weekend_request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Одобрить заявку", callback_data=f"confirm_weekend_for_barber: {weekend_request_id}"),
                InlineKeyboardButton(text="❌ Отклонить заявку", callback_data=f"cancel_weekend_for_barber: {weekend_request_id}")
            ]
        ]
    )

def slots_today_kb(booked_slots: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for app in booked_slots:
        time_str = app.appointment_date.strftime("%H:%M")
        builder.row(
            InlineKeyboardButton(
                text=f"❌ Отменить #{app.id} ({time_str})",
                callback_data=f"admin_cancel:{app.id}"
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data="admin_menu"
        )
    )
    return builder.as_markup()

admin_back_to_main_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text='⬅️ Назад', callback_data="back_to_main_menu"),
        ]
    ]
)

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

get_field_kb = InlineKeyboardMarkup(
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

def get_field_for_barber_kb() -> InlineKeyboardMarkup:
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
            InlineKeyboardButton(text="⬅️ Назад", callback_data=f"change_barber")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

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
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)