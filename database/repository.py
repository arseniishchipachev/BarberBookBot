from datetime import date, datetime, time

from sqlalchemy import delete, select, func, or_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from database.models import Barber, Service, ServiceCategory, Appointment, User, Schedule, WeekendRequest, \
    RequestStatus, AppointmentStatus, BlockReason, UserRole, ShiftPattern
from utils.clock import now_local, today_local
from .dto import BarberDTO, BookingDTO, ServiceDTO, UserDTO, WeekendRequestDTO, ShiftPatternDTO

BARBER_DTO_TO_COLUMN = {
    "name": "full_name",
    "number": "phone",
    "description": "description",
    "is_available": "is_available",
}


class BarberRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_active_barbers(self) -> list[BarberDTO]:
        """Получить всех активных мастеров."""
        query = select(Barber).where(
            Barber.is_available.is_(True),
            or_(Barber.dismissal_date.is_(None), Barber.dismissal_date > today_local()),
        )
        result = await self.session.scalars(query)
        barbers = result.all()

        return [
            BarberDTO(
                id=b.id,
                name=b.full_name,
                description=b.description or "",
                number=b.phone,
                is_available=b.is_available,
                user_id=b.user_id,
                dismissal_date=b.dismissal_date,
            )
            for b in barbers
        ]

    async def add_new_barber(self, name: str, phone: str, description: str, invite_token: str) -> int | None:
        """Создать нового барбера"""
        new_barber = Barber(
            full_name=name,
            phone=phone,
            description=description,
            invite_token=invite_token,
            is_available=True,
        )

        try:
            async with self.session.begin_nested():
                self.session.add(new_barber)
                await self.session.flush()
        except IntegrityError:
            return None

        return new_barber.id

    async def bind_barber_by_token(self, token: str, user_id: int) -> Barber | None:
        """Привязать Telegram-аккаунт к барберу по ссылке-приглашению"""
        barber = await self.session.scalar(
            select(Barber).where(Barber.invite_token == token, Barber.dismissal_date.is_(None)).with_for_update()
        )
        if barber is None:
            return None

        user = await self.session.get(User, user_id)
        if user is None:
            return None

        try:
            async with self.session.begin_nested():
                barber.user_id = user_id
                barber.invite_token = None
                user.role = UserRole.BARBER
                await self.session.flush()
        except IntegrityError:
            return None

        return barber

    async def is_phone_taken(self, phone: str) -> bool:
        """Проверить, есть ли барбер с таким номером телефона"""
        barber_id = await self.session.scalar(
            select(Barber.id).where(Barber.phone == phone)
        )
        return barber_id is not None

    async def get_active_pattern(self, barber_id: int, target_date: date) -> ShiftPatternDTO | None:
        """Получить шаблон смен, который действует на указанную дату"""
        stmt = (
            select(ShiftPattern)
            .where(
                ShiftPattern.barber_id == barber_id,
                ShiftPattern.start_date <= target_date,
            )
            .order_by(ShiftPattern.start_date.desc())
            .limit(1)
        )
        pattern = await self.session.scalar(stmt)
        if pattern is None:
            return None

        return ShiftPatternDTO(
            id=pattern.id,
            barber_id=pattern.barber_id,
            start_date=pattern.start_date,
            work_days=pattern.work_days,
            off_days=pattern.off_days,
            start_time=pattern.start_time,
            end_time=pattern.end_time,
        )

    async def save_shift_pattern(
            self,
            barber_id: int,
            start_date: date,
            work_days: int,
            off_days: int,
            start_time: time,
            end_time: time,
    ) -> None:
        """Сохранить шаблон смен. Если шаблон с такой датой начала уже есть — заменить его"""
        stmt = (
            pg_insert(ShiftPattern)
            .values(
                barber_id=barber_id,
                start_date=start_date,
                work_days=work_days,
                off_days=off_days,
                start_time=start_time,
                end_time=end_time,
            )
            .on_conflict_do_update(
                constraint="uq_shift_patterns_barber_start",
                set_={
                    "work_days": work_days,
                    "off_days": off_days,
                    "start_time": start_time,
                    "end_time": end_time,
                },
            )
        )
        await self.session.execute(stmt)

    async def set_working_day(self, barber_id: int, target_date: date, start_time: time, end_time: time) -> None:
        stmt = pg_insert(Schedule).values(
            barber_id=barber_id,
            date=target_date,
            start_time=start_time,
            end_time=end_time,
            is_working_day=True
        ).on_conflict_do_update(
            index_elements=["barber_id", "date"],
            set_={
                "is_working_day": True,
                "start_time": start_time,
                "end_time": end_time
            }
        )
        await self.session.execute(stmt)

    async def get_booked_dates_from(self, barber_id: int, from_date: date) -> list[date]:
        stmt = (
            select(func.date(Appointment.appointment_date)
                   ).
            where(
                Appointment.barber_id == barber_id,
                Appointment.status == AppointmentStatus.CONFIRMED,
                func.date(Appointment.appointment_date) >= from_date
            ).
            distinct().
            order_by(func.date(Appointment.appointment_date))
        )
        result = await self.session.scalars(stmt)
        booked_dates = list(result.all())
        return booked_dates

    async def get_staff_barbers(self) -> list[BarberDTO]:
        """Получить мастеров, которые ещё числятся в команде."""
        query = select(Barber).where(
            or_(Barber.dismissal_date.is_(None), Barber.dismissal_date > today_local())
        )
        result = await self.session.scalars(query)
        barbers = result.all()

        return [
            BarberDTO(
                id=b.id,
                name=b.full_name,
                description=b.description or "",
                number=b.phone,
                is_available=b.is_available,
                user_id=b.user_id,
                dismissal_date=b.dismissal_date,
            )
            for b in barbers
        ]

    async def update_barber_field(self, barber_id: int, field: str, value) -> bool:
        """Изменить одно поле барбера"""
        column = BARBER_DTO_TO_COLUMN.get(field)
        stmt = (
            update(Barber)
            .where(Barber.id == barber_id)
            .values({column: value})
        )
        try:
            async with self.session.begin_nested():
                await self.session.execute(stmt)
        except IntegrityError:
            return False
        return True

    async def get_barber_by_id(self, barber_id: int, *, for_update: bool = False) -> BarberDTO | None:
        """Получить мастера по его ID."""
        barber: Barber | None = await self.session.get(
            Barber, barber_id, with_for_update=True if for_update else None
        )
        if not barber:
            return None

        return BarberDTO(
            id=barber.id,
            name=barber.full_name,
            description=barber.description or "",
            number=barber.phone,
            is_available=barber.is_available,
            user_id=barber.user_id,
            dismissal_date=barber.dismissal_date,
        )

    async def get_by_user_id(self, user_id: int) -> BarberDTO | None:
        """Получить мастера по его User_ID."""
        stmt = select(Barber).where(Barber.user_id == user_id)
        barber: Barber | None = await self.session.scalar(stmt)
        if not barber:
            return None

        return BarberDTO(
            id=barber.id,
            name=barber.full_name,
            description=barber.description or "",
            number=barber.phone,
            is_available=barber.is_available,
            user_id=barber.user_id,
            dismissal_date=barber.dismissal_date,
        )

    async def schedule_dismissal(self, barber_id: int, dismissal_date: date) -> None:
        dismiss_today = dismissal_date <= today_local()
        stmt = (
            update(Barber)
            .where(Barber.id == barber_id)
            .values(dismissal_date=dismissal_date, invite_token=None)
            .returning(Barber.user_id)
        )
        if dismiss_today:
            stmt = stmt.values(is_available=False)
        user_id = await self.session.scalar(stmt)

        if dismiss_today and user_id is not None:
            await self.session.execute(
                update(User)
                .where(User.id == user_id, User.role == UserRole.BARBER)
                .values(role=UserRole.CLIENT)
            )

    async def add_booking(self, booking: BookingDTO) -> int | None:
        """Сохранить бронирование в таблицу appointments и вернуть его ID."""
        barber = await self.get_barber_by_id(booking.barber_id, for_update=True)
        if barber is None or not barber.can_book_on(booking.date_time.date()):
            return None

        new_appointment = Appointment(
            user_id=booking.user_id,
            barber_id=booking.barber_id,
            service_id=booking.service_id,
            appointment_date=booking.date_time,
            status=AppointmentStatus.CONFIRMED,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(new_appointment)
                await self.session.flush()
                return new_appointment.id
        except IntegrityError:
            return None

    async def block_slot(self, barber_id: int, slot_datetime: datetime, reason: BlockReason) -> int | None:
        """Заблокировать слот барбера (запись без клиента и услуги) и вернуть её ID.

        Возвращает None, если на это время уже есть запись или блокировка.
        """
        blocked_appointment = Appointment(
            user_id=None,
            barber_id=barber_id,
            service_id=None,
            appointment_date=slot_datetime,
            status=AppointmentStatus.BLOCKED,
            block_reason=reason,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(blocked_appointment)
                await self.session.flush()
                return blocked_appointment.id
        except IntegrityError:
            return None

    async def create_weekend_request(self, barber_id: int, target_date: date, reason: str | None) -> WeekendRequestDTO:
        """Создать заявку на выходной"""
        new_request = WeekendRequest(
            barber_id=barber_id,
            date=target_date,
            reason_weekend=reason,
            request_status=RequestStatus.PENDING
        )
        self.session.add(new_request)
        await self.session.flush()

        return WeekendRequestDTO(
            id=new_request.id,
            barber_id=new_request.barber_id,
            date=new_request.date,
            reason_weekend=new_request.reason_weekend,
            request_status=new_request.request_status.value
        )

    async def get_weekend_requests(self) -> list[WeekendRequestDTO]:
        """Получаем все необработанные заявки на выходные"""
        query = select(WeekendRequest).where(WeekendRequest.request_status == RequestStatus.PENDING)
        result = await self.session.scalars(query)
        weekend_requests = result.all()

        return [
            WeekendRequestDTO(
                id=r.id,
                barber_id=r.barber_id,
                date=r.date,
                reason_weekend=r.reason_weekend or None,
                request_status=RequestStatus.PENDING
            )
            for r in weekend_requests
        ]

    async def get_request_for_id(self, request_id: int) -> WeekendRequestDTO | None:
        """Получаем заявку по ее айди"""
        request: WeekendRequest | None = await self.session.get(WeekendRequest, request_id)
        if not request:
            return None

        return WeekendRequestDTO(
            id=request.id,
            barber_id=request.barber_id,
            date=request.date,
            reason_weekend=request.reason_weekend,
            request_status=request.request_status,
        )

    async def approve_weekend_request(self, request_id: int) -> WeekendRequest | None:
        """Создать выходной после подтверждения"""
        weekend_request = await self.session.get(WeekendRequest, request_id)
        if weekend_request is None or weekend_request.request_status != RequestStatus.PENDING:
            return None

        weekend_request.request_status = RequestStatus.CONFIRMED

        schedule = await self.session.scalar(
            select(Schedule).where(
                Schedule.barber_id == weekend_request.barber_id,
                Schedule.date == weekend_request.date,
            )
        )
        if schedule is None:
            self.session.add(
                Schedule(
                    barber_id=weekend_request.barber_id,
                    date=weekend_request.date,
                    is_working_day=False,
                )
            )
        else:
            schedule.is_working_day = False

        return weekend_request

    async def cancel_weekend_request(self, request_id: int) -> WeekendRequest | None:
        """Отклонить заявку на выходной"""
        weekend_request: WeekendRequest | None = await self.session.get(WeekendRequest, request_id)
        if weekend_request is None or weekend_request.request_status != RequestStatus.PENDING:
            return None

        weekend_request.request_status = RequestStatus.CANCELED
        await self.session.flush()

        return weekend_request

    async def get_schedule_for_date(self, barber_id: int, target_date: date) -> Schedule | None:
        """Получить график мастера на конкретный день."""
        stmt = (
            select(Schedule).where(Schedule.barber_id == barber_id, Schedule.date == target_date)
        )
        return await self.session.scalar(stmt)

    async def get_user_bookings(self, user_id: int):
        """Возвращает список активных записей пользователя вместе с инфой о мастере и услуге."""
        stmt = (
            select(Appointment, Barber)
            .join(Barber, Appointment.barber_id == Barber.id)
            .options(selectinload(Appointment.service))
            .where(Appointment.user_id == user_id, Appointment.appointment_date >= now_local(), Appointment.status == AppointmentStatus.CONFIRMED)
            .order_by(Appointment.appointment_date)
        )
        result = await self.session.execute(stmt)
        return result.all()

    async def get_booking_slots(self, barber_id: int, target_date: date) -> list[str]:
        """Возвращает список занятых часов (например, ['11:00', '15:00']) на выбранный день."""
        stmt = (
            select(Appointment.appointment_date).where(
                Appointment.barber_id == barber_id,
                Appointment.status.in_([AppointmentStatus.CONFIRMED, AppointmentStatus.BLOCKED]),
                func.date(Appointment.appointment_date) == target_date
            )
        )

        result = await self.session.execute(stmt)
        booked_datetimes = result.scalars().all()
        return [dt.strftime("%H:%M") for dt in booked_datetimes]

    async def delete_booking(self, booking_id: int, user_id: int) -> bool:
        """Удаляет запись пользователя по ID."""
        stmt = select(Appointment).where(
            Appointment.id == booking_id,
            Appointment.user_id == user_id,
            Appointment.appointment_date >= now_local()
        )
        result = await self.session.execute(stmt)
        booking = result.scalar_one_or_none()

        if booking:
            await self.session.delete(booking)
            await self.session.flush()
            return True
        return False


class ServiceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def delete_service(self, service_id: int) -> str | None:
        service = await self.session.scalar(
            select(Service).where(Service.id == service_id).with_for_update()
        )
        if service is None:
            return None

        service_name = service.service_name
        await self.session.execute(
            update(Appointment)
            .where(Appointment.service_id == service_id)
            .values(
                service_id=None,
                deleted_service_name=service_name,
                deleted_service_price=service.price,
            )
        )
        await self.session.execute(delete(Service).where(Service.id == service_id))
        return service_name

    async def get_all_services(self) -> list[ServiceDTO]:
        """Получить все услуги с жадной загрузкой их категорий."""
        query = select(Service).options(selectinload(Service.category))
        result = await self.session.scalars(query)
        services = result.all()

        return [
            ServiceDTO(
                id=s.id,
                category_services=s.category.name_category,
                service_name=s.service_name,
                description=s.description or "",
                price=s.price,
            )
            for s in services
        ]

    async def get_service_by_id(self, service_id: int) -> ServiceDTO | None:
        """Получить услугу по её ID."""
        query = (
            select(Service)
            .where(Service.id == service_id)
            .options(selectinload(Service.category))
        )
        service = await self.session.scalar(query)
        if not service:
            return None

        return ServiceDTO(
            id=service.id,
            category_services=service.category.name_category,
            service_name=service.service_name,
            description=service.description or "",
            price=service.price,
        )

    async def get_services_by_category(self, category_code: str) -> list[ServiceDTO]:
        """Получить услуги конкретной категории (haircut, beard и т.д.)."""
        query = (
            select(Service)
            .join(Service.category)
            .where(ServiceCategory.name_category == category_code)
            .options(selectinload(Service.category))
        )
        result = await self.session.scalars(query)
        services = result.all()

        return [
            ServiceDTO(
                id=s.id,
                category_services=category_code,
                service_name=s.service_name,
                description=s.description or "",
                price=s.price,
            )
            for s in services
        ]

    async def update_service_field(self, service_id: int, field: str, value) -> bool:
        """Изменить одно поле услуги"""
        stmt = (
            update(Service)
            .where(Service.id == service_id)
            .values({field: value})
        )
        try:
            async with self.session.begin_nested():
                await self.session.execute(stmt)
        except IntegrityError:
            return False
        return True

    async def add_service(self, service_name: str, description: str, price: int, category_code: str) -> int | None:
        """Добавление нового сервиса. Возвращает id услуги или None, если создать не удалось"""
        category_id = await self.session.scalar(
            select(ServiceCategory.id).where(ServiceCategory.name_category == category_code)
        )
        if category_id is None:
            return None

        new_service = Service(
            service_name=service_name,
            description=description,
            price=price,
            category_services_id=category_id,
        )

        try:
            async with self.session.begin_nested():
                self.session.add(new_service)
                await self.session.flush()
        except IntegrityError:
            return None

        return new_service.id

    async def is_service_name_taken(self, service_name: str) -> bool:
        """Проверить, есть ли услуга с таким названием"""
        service_id = await self.session.scalar(
            select(Service.id).where(Service.service_name == service_name)
        )
        return service_id is not None


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, tg_id: int) -> UserDTO | None:
        """Поиск пользователя по Telegram ID."""
        user: User | None = await self.session.get(User, tg_id)
        if not user:
            return None
        return UserDTO(
            id=user.id,
            full_name=user.full_name,
            phone=user.phone,
            created_at=user.created_at,
        )

    async def get_or_create(
            self, tg_id: int, full_name: str, phone: str | None = None
    ) -> UserDTO:
        """
        Получает пользователя из БД. Если его нет — регистрирует.
        Если имя изменилось в Telegram — обновляет его.
        """
        user: User | None = await self.session.get(User, tg_id)

        if not user:
            user = User(
                id=tg_id,
                full_name=full_name,
                phone=phone,
            )
            self.session.add(user)
            await self.session.flush()
            await self.session.refresh(user)
        else:
            if user.full_name != full_name:
                user.full_name = full_name
            if phone and not user.phone:
                user.phone = phone
            await self.session.flush()

        assert user is not None

        return UserDTO(
            id=user.id,
            full_name=user.full_name,
            phone=user.phone,
            created_at=user.created_at
        )

    async def update_phone(self, tg_id: int, phone: str) -> bool:
        """Обновляет номер телефона пользователя."""
        user = await self.session.get(User, tg_id)
        if not user:
            return False
        user.phone = phone
        await self.session.flush()
        return True


class AppointmentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_appointments_by_date(self, target_date: date) -> list[Appointment]:
        """Все активные записи и блокировки всех барберов на указанную дату."""
        stmt = (
            select(Appointment)
            .options(
                selectinload(Appointment.barber),
                selectinload(Appointment.service),
                selectinload(Appointment.user),
            )
            .where(
                func.date(Appointment.appointment_date) == target_date,
                Appointment.status.in_([AppointmentStatus.CONFIRMED, AppointmentStatus.BLOCKED]),
            )
            .order_by(Appointment.barber_id, Appointment.appointment_date)
        )
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def get_barber_appointments_by_date(self, barber_id: int, target_date: date) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .options(
                selectinload(Appointment.service),
                selectinload(Appointment.user),
            )
            .where(
                Appointment.barber_id == barber_id,
                func.date(Appointment.appointment_date) == target_date,
                Appointment.status.in_([AppointmentStatus.CONFIRMED, AppointmentStatus.BLOCKED]),
            )
            .order_by(Appointment.appointment_date)
        )
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def get_barber_appointments_from_date(
        self, barber_id: int, from_date: date, *, for_update: bool = False
    ) -> list[Appointment]:
        start_datetime = datetime.combine(from_date, time.min)
        stmt = (
            select(Appointment).
            options(
                selectinload(Appointment.barber),
                selectinload(Appointment.service),
                selectinload(Appointment.user),
            ).
            where(
                Appointment.barber_id == barber_id,
                Appointment.appointment_date >= start_datetime,
                Appointment.status == AppointmentStatus.CONFIRMED,
            ).
            order_by(Appointment.appointment_date, Appointment.id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def get_appointment_by_id(self, appointment_id: int, *, for_update: bool = False) -> Appointment | None:
        """Получить запись по ID вместе с барбером, клиентом и услугой."""
        stmt = (
            select(Appointment)
            .options(
                selectinload(Appointment.barber),
                selectinload(Appointment.user),
                selectinload(Appointment.service),
            )
            .where(Appointment.id == appointment_id)
        )
        if for_update:
            stmt = stmt.with_for_update()
        return await self.session.scalar(stmt)

    async def delete_appointment(self, appointment: Appointment) -> None:
        """Удалить запись или блокировку (используется админом)."""
        await self.session.delete(appointment)
        await self.session.flush()
