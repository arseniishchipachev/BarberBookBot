from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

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
            InlineKeyboardButton(text="⚙️ Управление услугами (добавить / изменить цену)", callback_data="admin_change_services"),
        ],
        [
            InlineKeyboardButton(text="🧔 Мастера (добавить мастера / график)", callback_data="admin_change_barbers"),
            InlineKeyboardButton(text="🏖 Заявки на выходные", callback_data="admin_weekend_requests"),
        ],
        [
            InlineKeyboardButton(text="👤 Переключиться в режим клиента", callback_data="admin_back_to_main_menu"),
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