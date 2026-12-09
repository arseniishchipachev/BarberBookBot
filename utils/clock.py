from datetime import date, datetime

from config import TIMEZONE


def now_local() -> datetime:
    """Текущие дата и время барбершопа.

    Возвращается без часового пояса (naive), чтобы можно было сравнивать
    с appointment_date из базы, которое тоже хранится без пояса.
    """
    return datetime.now(TIMEZONE).replace(tzinfo=None)


def today_local() -> date:
    """Сегодняшняя дата по часовому поясу барбершопа."""
    return now_local().date()