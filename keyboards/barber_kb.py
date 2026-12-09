from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.models import AppointmentStatus
from utils.clock import now_local, today_local
from datetime import date, timedelta
from services.slots import WORKING_HOURS

main_menu_button = InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")

main_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="📅 Расписание", callback_data="barber_schedule"),
        ],
        [
            InlineKeyboardButton(text="🔒 Занять слот (с улицы / перерыв)", callback_data="barber_blocked_slot"),
        ],
        [
            InlineKeyboardButton(text="🏖 Запросить выходной", callback_data="barber_choose_weekend"),
        ]
    ]
)

def get_cancel_booking_by_barber_kb(booking_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отменить (Форс-мажор)", callback_data=f"barber_cancel:{booking_id}")]
        ]
    )

def get_cancel_reasons_kb(booking_id: int) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(
                text="🤒 Болезнь мастера",
                callback_data=f"b_reason:{booking_id}:illness"
            )
        ],
        [
            InlineKeyboardButton(
                text="⏳ Сдвиг расписания / накладка",
                callback_data=f"b_reason:{booking_id}:schedule"
            )
        ],
        [
            InlineKeyboardButton(
                text="🛠 Форс-мажор / сбой",
                callback_data=f"b_reason:{booking_id}:force_majeure"
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Назад",
                callback_data=f"barber_schedule"
            )
        ],
        [
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data="main_menu"
            )
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


RU_WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


def get_barber_dates_kb(week_offset: int = 0) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    today = today_local()

    current_monday = today - timedelta(days=today.weekday())

    target_monday = current_monday + timedelta(weeks=week_offset)

    for i in range(7):
        day = target_monday + timedelta(days=i)

        if day < today:
            continue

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
                callback_data=f"select_date:{day_str}",
            )
        )

    nav_buttons = []
    if week_offset > 0:
        nav_buttons.append(
            InlineKeyboardButton(
                text="⬅️ Пред. неделя",
                callback_data=f"dates_page:{week_offset - 1}",
            )
        )
    if week_offset < 3:
        nav_buttons.append(
            InlineKeyboardButton(
                text="След. неделя ➡️",
                callback_data=f"dates_page:{week_offset + 1}",
            )
        )

    if nav_buttons:
        builder.row(*nav_buttons)

    builder.row(InlineKeyboardButton(text="⬅️ Назад", callback_data="main_menu"))

    return builder.as_markup()

back_to_schedule_dates_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ Назад к выбору даты", callback_data="barber_schedule"),
        ],
        [
            main_menu_button
        ]
    ]
)

def get_schedule_day_kb(appointments: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    for app in appointments:
        if app.appointment_date < now_local():
            continue
        time_str = app.appointment_date.strftime("%H:%M")

        if app.status == AppointmentStatus.BLOCKED:
            builder.row(
                InlineKeyboardButton(
                    text=f"🔓 Снять блокировку {time_str}",
                    callback_data=f"unblock_slot:{app.id}"
                )
            )
        else:
            builder.row(
                InlineKeyboardButton(
                    text=f"❌ Отменить {time_str} - {app.user.full_name or 'Клиент'}",
                    callback_data=f"barber_cancel:{app.id}"
                )
            )

    builder.row(
        InlineKeyboardButton(
            text="⬅️ Назад к выбору даты",
            callback_data="barber_schedule"
        )
    )
    builder.row(
        main_menu_button
    )
    return builder.as_markup()

get_reason_for_weekend_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🤒 Плохое самочувствие / болезнь", callback_data="weekend_reason:sick"),
        ],
        [
            InlineKeyboardButton(text="🏠 Семейные обстоятельства", callback_data="weekend_reason:family")
        ],
        [
            InlineKeyboardButton(text="📚 Учёба", callback_data="weekend_reason:study"),
        ],
        [
            InlineKeyboardButton(text="☕️ Личные дела / отгул", callback_data="weekend_reason:personal")
        ],
        [
            InlineKeyboardButton(text="⬅️ Назад к выбору даты", callback_data="barber_choose_weekend")
        ],
        [
            main_menu_button
        ]
    ]
)

back_to_dates_or_schedule_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️ Назад к выбору даты", callback_data="barber_choose_weekend"),
        ],
        [
            InlineKeyboardButton(text="📅 Перейти к просмотру расписания", callback_data="barber_schedule")
        ],
        [
            main_menu_button
        ]
    ]
)

confirm_weekend_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Отправить заявку", callback_data="confirm_weekend"),
        ],
        [
            InlineKeyboardButton(text="❌ Отменить заявку", callback_data="cancel_weekend")
        ]
    ]
)

back_to_main_menu_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")
        ]
    ]
)

def get_time_slots_for_block_kb(booked_slots: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    free_slots = [slot for slot in WORKING_HOURS if slot not in booked_slots]

    for slot in free_slots:
        builder.add(InlineKeyboardButton(text=f"🕒 {slot}", callback_data=f"select_time:{slot}"))

    builder.adjust(3)
    builder.row(InlineKeyboardButton(text="⬅️ Выбрать другой день", callback_data="barber_blocked_slot"))
    builder.row(main_menu_button)
    return builder.as_markup()

def get_reason_for_blocked_slots_kb(target_date: str) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(
                text="🚶‍♂️ Клиент с улицы",
                callback_data="reason_for_blocked:client"
            ),
            InlineKeyboardButton(
                text="☕️ Перерыв / Обед",
                callback_data="reason_for_blocked:break"
            )
        ],
        [
            InlineKeyboardButton(
                text="🛠 Технический блок",
                callback_data="reason_for_blocked:tech"
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Выбрать другое время",
                callback_data=f"select_date:{target_date}"
            )
        ],
        [
            main_menu_button
        ]
    ]
    return InlineKeyboardMarkup(
        inline_keyboard=buttons
    )

final_blocked_slot_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text='✅ Подтвердить блокировку', callback_data='confirm_blocked'),
        ],
        [
            InlineKeyboardButton(text='❌ Отменить блокировку', callback_data='cancel_blocked')
        ]
    ]
)