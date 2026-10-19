from datetime import date

from database.repository import BarberRepository
from utils.clock import now_local, today_local

WORKING_HOURS = [f"{hour:02d}:00" for hour in range(10, 22)]

async def get_unavailable_slots(barber_repo: BarberRepository, barber_id: int, target_date: date) -> list[str]:
    """Слоты, на которые нельзя записаться: уже занятые и (если дата — сегодня) уже прошедшие."""
    unavailable = await barber_repo.get_booking_slots(barber_id, target_date)

    if target_date == today_local():
        current_time = now_local().strftime("%H:%M")
        unavailable += [slot for slot in WORKING_HOURS if slot <= current_time]

    return unavailable
