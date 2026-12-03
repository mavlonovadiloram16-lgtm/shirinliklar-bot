from aiogram.fsm.state import State, StatesGroup


class CheckoutStates(StatesGroup):
    phone = State()
    shipping = State()
    address = State()
    payment = State()
    note = State()
    confirm = State()


class ProductStates(StatesGroup):
    name = State()
    category = State()
    description = State()
    price = State()
    photo = State()
    edit_price = State()  # Admin mahsulot narxini tahrirlayotganda ishlatiladi.


class BroadcastStates(StatesGroup):
    message = State()


class SearchStates(StatesGroup):
    query = State()
