from aiogram.fsm.state import State, StatesGroup

class BookingState(StatesGroup):
    choosing_category = State()
    choosing_service = State()
    choosing_barber = State()
    choosing_date = State()
    choosing_time = State()
    waiting_for_phone = State()
    confirm_booking = State()

class AdminNewServiceState(StatesGroup):
    waiting_for_name = State()
    waiting_for_description = State()
    choosing_category = State()
    waiting_for_price = State()
    confirm = State()

class AdminChangeServiceState(StatesGroup):
    choosing_service = State()
    choosing_field = State()
    choosing_category = State()
    waiting_for_value = State()
    confirm = State()

class AdminNewBarberState(StatesGroup):
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_description = State()
    confirm = State()

class AdminScheduleState(StatesGroup):
    choosing_barber = State()
    choosing_template = State()
    waiting_for_work_days_and_days_off = State()
    choosing_start_date = State()
    choosing_hours = State()
    choosing_start_time_and_end_time = State()
    confirm = State()

class AdminChangeBarberState(StatesGroup):
    choosing_barber = State()
    choosing_field = State()
    dismissing_barber = State()
    waiting_for_value = State()
    choosing_available = State()
    confirm = State()

class BarberBlockedSlotsState(StatesGroup):
    choosing_date = State()
    choosing_time = State()
    choosing_reason = State()
    confirm_blocked_slot = State()

class BarberScheduledState(StatesGroup):
    choosing_date = State()

class BarberWeekendState(StatesGroup):
    choosing_date = State()
    choosing_reason = State()
    confirm_creation = State()