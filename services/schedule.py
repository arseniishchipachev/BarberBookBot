from dataclasses import dataclass
from datetime import date, time, timedelta

from database.repository import BarberRepository
from utils.clock import today_local

DEFAULT_START_TIME = time(10, 0)
DEFAULT_END_TIME = time(22, 0)

@dataclass
class WorkDay:
    is_working: bool
    start_time: time
    end_time: time

def is_working_day_by_pattern(target_date: date, start_date: date, work_days: int, off_days: int) -> bool:

    days_gone = (target_date - start_date).days
    day_in_cycle = days_gone % (work_days + off_days)
    is_working = day_in_cycle < work_days

    return is_working

async def get_work_day(barber_repo: BarberRepository, barber_id: int, target_date: date) -> WorkDay:
    schedule = await barber_repo.get_schedule_for_date(barber_id, target_date)
    if schedule:
        if not schedule.is_working_day:
            return WorkDay(
                is_working=False,
                start_time=DEFAULT_START_TIME,
                end_time=DEFAULT_END_TIME,
            )

        return WorkDay(
            is_working=True,
            start_time=schedule.start_time or DEFAULT_START_TIME,
            end_time=schedule.end_time or DEFAULT_END_TIME,
        )

    pattern = await barber_repo.get_active_pattern(barber_id, target_date)
    if pattern:
        return WorkDay(
            is_working=is_working_day_by_pattern(
                target_date, pattern.start_date, pattern.work_days, pattern.off_days
            ),
            start_time=pattern.start_time,
            end_time=pattern.end_time,
        )

    return WorkDay(
        is_working=True,
        start_time=DEFAULT_START_TIME,
        end_time=DEFAULT_END_TIME,
    )

async def get_working_dates(barber_repo: BarberRepository, barber_id: int, week_offset: int) -> list[date]:
    today = today_local()
    start_day = today + timedelta(days=week_offset * 7)
    working_dates = []

    for i in range(7):
        day = start_day + timedelta(days=i)
        work_day = await get_work_day(barber_repo, barber_id, day)
        if work_day.is_working:
            working_dates.append(day)

    return working_dates

async def get_status_change(barber_repo: BarberRepository, barber_id: int, from_date: date, max_days: int = 30) -> tuple[bool, date | None]:
    today_working = await get_work_day(barber_repo, barber_id, from_date)

    for i in range(1, max_days + 1):
        next_date = from_date + timedelta(days=i)
        next_working = await get_work_day(barber_repo, barber_id, next_date)
        if next_working.is_working != today_working.is_working:
            return today_working.is_working, next_date
    return today_working.is_working, None

async def keep_booked_days_working(barber_repo: BarberRepository, barber_id: int, from_date: date) -> list[date]:
    booked_dates = await barber_repo.get_booked_dates_from(barber_id, from_date)
    kept_dates = []

    for booked_date in booked_dates:
        schedule = await barber_repo.get_schedule_for_date(barber_id, booked_date)
        if schedule:
            continue

        work_day = await get_work_day(barber_repo, barber_id, booked_date)
        if work_day.is_working:
            continue

        await barber_repo.set_working_day(barber_id, booked_date, work_day.start_time, work_day.end_time)
        kept_dates.append(booked_date)

    return kept_dates