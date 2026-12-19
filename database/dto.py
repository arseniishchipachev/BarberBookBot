from dataclasses import dataclass
from datetime import datetime, date, time

@dataclass
class BarberDTO:
    id: int
    name: str
    description: str
    number: str
    is_available: bool
    user_id: int
    dismissal_date: date | None = None

    def can_book_on(self, target_date: date) -> bool:
        return self.is_available and (self.dismissal_date is None or target_date < self.dismissal_date)

@dataclass
class ServiceDTO:
    id: int
    category_services: str
    service_name: str
    description: str
    price: int

@dataclass
class BookingDTO:
    id: int
    user_id: int
    barber_id: int
    service_id: int
    date_time: datetime

@dataclass
class UserDTO:
    id: int
    full_name: str
    phone: str | None = None
    created_at: datetime | None = None

@dataclass
class WeekendRequestDTO:
    id: int
    barber_id: int
    date: date
    reason_weekend: str | None
    request_status: str

@dataclass
class ShiftPatternDTO:
    id: int
    barber_id: int
    start_date: date
    work_days: int
    off_days: int
    start_time: time
    end_time: time
