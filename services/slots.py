from datetime import date, time
from config import SHOP_OPEN_TIME, SHOP_CLOSE_TIME

from database.repository import BarberRepository
from services.schedule import get_work_day
from utils.clock import now_local, today_local

WORKING_HOURS = [f"{hour:02d}:00" for hour in range(SHOP_OPEN_TIME.hour, SHOP_CLOSE_TIME.hour)]

async def get_unavailable_slots(barber_repo: BarberRepository, barber_id: int, target_date: date) -> list[str]:
    """Слоты, на которые нельзя записаться: уже занятые и (если дата — сегодня) уже прошедшие."""
    unavailable = await barber_repo.get_booking_slots(barber_id, target_date)
    work_day = await get_work_day(barber_repo, barber_id, target_date)

    current_time = now_local().strftime("%H:%M")

    for slot in WORKING_HOURS:
        slot_time = time.fromisoformat(slot)

        if target_date == today_local():
            if slot <= current_time:
                unavailable.append(slot)

        if slot_time < work_day.start_time or slot_time >= work_day.end_time:
            unavailable.append(slot)
    return unavailable
