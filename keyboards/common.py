from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

MAIN_MENU_TEXT = "🏠 Главное меню"

main_reply_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=MAIN_MENU_TEXT)]
    ],
    resize_keyboard=True
)

RU_WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

REASON_MAP = {
    'client':'‍🚶‍♂️ Клиент с улицы',
    'break':'☕️ Перерыв / Обед',
    'tech':'🛠 Технический блок'
}