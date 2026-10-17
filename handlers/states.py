from aiogram.fsm.state import State, StatesGroup

class BookingState(StatesGroup):
    choosing_category = State()
    choosing_service = State()
    choosing_barber = State()
    choosing_date = State()
    choosing_time = State()
    confirm_booking = State()

class AdminNewServiceState(StatesGroup):
    waiting_for_name = State()
    waiting_for_description = State()
    choosing_category = State()
    confirm_creation = State()

class AdminNewBarberState(StatesGroup):
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_description = State()
    confirm_creation = State()

class AdminMakeWeekendState(StatesGroup):
    viewing_applications = State()
    choosing_applications = State()
    confirm_applications = State()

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