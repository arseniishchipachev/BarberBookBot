from datetime import datetime, date, time
from enum import StrEnum
from typing import Optional

from sqlalchemy import BigInteger, Boolean, String, ForeignKey, DateTime, func, Enum, Date, Time, UniqueConstraint, \
    Index, text, Integer
from sqlalchemy.orm import Mapped, relationship, mapped_column

from database.database import Base


class UserRole(StrEnum):
    ADMIN = 'admin'
    CLIENT = 'client'
    BARBER = 'barber'

class AppointmentStatus(StrEnum):
    CONFIRMED = 'confirmed'
    CANCELED_BY_CLIENT = 'canceled_by_client'
    CANCELED_BY_BARBER = 'canceled_by_barber'
    BLOCKED = 'blocked'
    COMPLETED = 'completed'

class RequestStatus(StrEnum):
    CONFIRMED = 'confirmed'
    CANCELED = 'canceled'
    PENDING = 'pending'

class BlockReason(StrEnum):
    CLIENT = 'client'
    TECH = 'tech'
    BREAK = 'break'

class User(Base):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    full_name: Mapped[str] = mapped_column(String(128))
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.CLIENT, server_default=UserRole.CLIENT.name, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    barber_profile: Mapped[Optional['Barber']] = relationship(back_populates="user_data", cascade="all, delete-orphan")
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="user")

class Barber(Base):
    __tablename__ = 'barbers'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)
    phone: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    dismissal_date: Mapped[date | None] = mapped_column(Date)
    invite_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=True)

    user_data: Mapped["User"] = relationship(back_populates="barber_profile")
    schedules: Mapped[list["Schedule"]] = relationship(back_populates="barber", cascade="all, delete-orphan")
    weekend_requests: Mapped[list["WeekendRequest"]] = relationship(back_populates="barber", cascade="all, delete-orphan")
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="barber")
    shift_patterns: Mapped[list["ShiftPattern"]] = relationship(back_populates="barber", cascade="all, delete-orphan")

class ServiceCategory(Base):
    __tablename__ = 'category_services'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name_category: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    services: Mapped[list["Service"]] = relationship(back_populates="category")


class Service(Base):
    __tablename__ = 'services'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    service_name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(256), nullable=True)
    price: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    category_services_id: Mapped[int] = mapped_column(BigInteger, ForeignKey('category_services.id'))

    category: Mapped["ServiceCategory"] = relationship(back_populates="services")
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="service")

class  Schedule(Base):
    __tablename__ = 'schedules'
    __table_args__ = (UniqueConstraint("barber_id", "date"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    barber_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("barbers.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    is_working_day: Mapped[bool] = mapped_column(default=True, nullable=False)

    barber: Mapped["Barber"] = relationship(back_populates="schedules")

class WeekendRequest(Base):
    __tablename__ = 'weekend_requests'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    barber_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("barbers.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    reason_weekend: Mapped[str] = mapped_column(String(128), nullable=True)
    request_status: Mapped[RequestStatus] = mapped_column(Enum(RequestStatus), default=RequestStatus.PENDING, nullable=False)

    barber: Mapped["Barber"] = relationship(back_populates="weekend_requests")

class Appointment(Base):
    __tablename__ = 'appointments'
    __table_args__ = (Index("uq_appointments_barber_date_active","barber_id", "appointment_date",unique=True, postgresql_where=text("status in ('CONFIRMED', 'BLOCKED')")),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    barber_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("barbers.id"))
    service_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("services.id"))
    deleted_service_name: Mapped[str | None] = mapped_column(String(128))
    deleted_service_price: Mapped[int | None] = mapped_column(Integer)

    appointment_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[AppointmentStatus] = mapped_column(Enum(AppointmentStatus), default=AppointmentStatus.CONFIRMED)
    block_reason: Mapped[BlockReason] = mapped_column(Enum(BlockReason), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="appointments")
    barber: Mapped["Barber"] = relationship(back_populates="appointments")
    service: Mapped[Optional["Service"]] = relationship(back_populates="appointments")

    @property
    def service_name(self) -> str:
        if self.service is not None:
            return self.service.service_name
        return self.deleted_service_name or "Услуга не указана"

    @property
    def service_price(self) -> int | None:
        if self.service is not None:
            return self.service.price
        return self.deleted_service_price

class ShiftPattern(Base):
    __tablename__ = "shift_patterns"
    __table_args__ = (UniqueConstraint("barber_id", "start_date", name="uq_shift_patterns_barber_start"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    work_days: Mapped[int] = mapped_column(Integer, nullable=False)
    off_days: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)

    barber_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("barbers.id", ondelete="CASCADE"), nullable=False)
    barber: Mapped["Barber"] = relationship(back_populates="shift_patterns")
