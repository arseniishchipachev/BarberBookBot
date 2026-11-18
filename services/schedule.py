from datetime import date, time
from dataclasses import dataclass
from database.repository import BarberRepository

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