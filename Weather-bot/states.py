from aiogram.fsm.state import StatesGroup, State


class AddEvent(StatesGroup):
    choosing_location_method = State()
    waiting_for_location = State()
    waiting_for_address = State()
    waiting_for_title = State()
    waiting_for_description = State()
    waiting_for_time = State()


class FindEvent(StatesGroup):
    choosing_location_method = State()
    waiting_for_location = State()
    waiting_for_address = State()
    waiting_for_radius = State()
