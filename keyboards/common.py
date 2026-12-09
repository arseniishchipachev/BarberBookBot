from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

MAIN_MENU_TEXT = "🏠 Главное меню"

main_reply_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=MAIN_MENU_TEXT)]
    ],
    resize_keyboard=True
)