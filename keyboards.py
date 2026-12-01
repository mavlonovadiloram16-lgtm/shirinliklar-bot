from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder


MAIN_MENU = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🧁 Pishiriqlar"), KeyboardButton(text="🔎 Qidirish")],
        [KeyboardButton(text="🛒 Savatim"), KeyboardButton(text="📦 Buyurtmalarim")],
        [KeyboardButton(text="📞 Aloqa")],
    ],
    resize_keyboard=True,
    input_field_placeholder="Kerakli bo‘limni tanlang",
)


def categories_keyboard(categories: list[str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🍰 Barcha pishiriqlar", callback_data="catalog:all")
    for index, category in enumerate(categories):
        builder.button(text=f"📂 {category}", callback_data=f"catalog:cat:{index}")
    builder.button(text="⬅️ Bosh menyu", callback_data="menu")
    builder.adjust(1, 2)
    return builder.as_markup()


def product_keyboard(product_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Savatga qo‘shish", callback_data=f"product:add:{product_id}")
    builder.button(text="🛒 Savatni ko‘rish", callback_data="cart:open")
    builder.button(text="⬅️ Katalog", callback_data="catalog:open")
    builder.adjust(1)
    return builder.as_markup()


def cart_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in items[:20]:
        pid = int(item["id"])
        builder.row(
            InlineKeyboardButton(text=f"➖ {item['name'][:18]}", callback_data=f"cart:dec:{pid}"),
            InlineKeyboardButton(text=f"{item['quantity']} dona", callback_data="noop"),
            InlineKeyboardButton(text="➕", callback_data=f"cart:inc:{pid}"),
            InlineKeyboardButton(text="🗑", callback_data=f"cart:rm:{pid}"),
        )
    if items:
        builder.row(InlineKeyboardButton(text="✅ Buyurtma berish", callback_data="checkout:start"))
        builder.row(InlineKeyboardButton(text="🧹 Savatni tozalash", callback_data="cart:clear"))
    builder.row(InlineKeyboardButton(text="⬅️ Katalog", callback_data="catalog:open"))
    return builder.as_markup()


def contact_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Telefon raqamimni yuborish", request_contact=True)],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def shipping_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🚚 Yetkazib berish"), KeyboardButton(text="🏃 O‘zim olib ketaman")],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def payment_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💵 Naqd pul")],
            [KeyboardButton(text="💳 Karta (operator bilan kelishiladi)")],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def skip_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⏭ O‘tkazib yuborish")],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def order_confirm_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Buyurtmani tasdiqlash", callback_data="checkout:confirm")
    builder.button(text="❌ Bekor qilish", callback_data="checkout:cancel")
    builder.adjust(1)
    return builder.as_markup()


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Mahsulot qo‘shish", callback_data="admin:add_product")
    builder.button(text="🧁 Mahsulotlarni boshqarish", callback_data="admin:products")
    builder.button(text="📦 Buyurtmalar", callback_data="admin:orders")
    builder.button(text="📊 Statistika", callback_data="admin:stats")
    builder.button(text="📣 Xabar yuborish", callback_data="admin:broadcast")
    builder.button(text="⬅️ Bosh menyu", callback_data="menu")
    builder.adjust(1)
    return builder.as_markup()


def admin_products_keyboard(products: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for product in products[:40]:
        state = "🟢" if product["is_active"] else "🔴"
        label = f"{state} #{product['id']} {product['name']}"
        builder.row(
            InlineKeyboardButton(text=label[:55], callback_data=f"admin:toggle:{product['id']}"),
            InlineKeyboardButton(text="💰 Narx", callback_data=f"admin:price:{product['id']}"),
        )
    builder.button(text="⬅️ Admin panel", callback_data="admin:home")
    builder.adjust(1)
    return builder.as_markup()


def admin_orders_keyboard(orders: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for order in orders[:20]:
        label = f"#{order['id']} · {order['full_name'][:16]} · {order['status']}"
        builder.button(text=label[:60], callback_data=f"admin:order:{order['id']}")
    builder.button(text="⬅️ Admin panel", callback_data="admin:home")
    builder.adjust(1)
    return builder.as_markup()


STATUS_CALLBACKS = {
    "accept": "Qabul qilindi",
    "prepare": "Tayyorlanmoqda",
    "delivery": "Yetkazilmoqda",
    "done": "Bajarildi",
    "cancel": "Bekor qilindi",
}


def admin_order_status_keyboard(order_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Qabul qilindi", callback_data=f"admin:status:{order_id}:accept")
    builder.button(text="👩‍🍳 Tayyorlanmoqda", callback_data=f"admin:status:{order_id}:prepare")
    builder.button(text="🚚 Yetkazilmoqda", callback_data=f"admin:status:{order_id}:delivery")
    builder.button(text="🏁 Bajarildi", callback_data=f"admin:status:{order_id}:done")
    builder.button(text="❌ Bekor qilindi", callback_data=f"admin:status:{order_id}:cancel")
    builder.button(text="⬅️ Buyurtmalar", callback_data="admin:orders")
    builder.adjust(1)
    return builder.as_markup()


def back_to_admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅️ Admin panel", callback_data="admin:home")]]
    )
