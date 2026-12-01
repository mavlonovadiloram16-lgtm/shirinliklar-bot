from __future__ import annotations

import logging
import asyncio
from html import escape
from typing import Any

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, CallbackQuery, Message

from config import Settings
from database import Database
from keyboards import (
    MAIN_MENU,
    STATUS_CALLBACKS,
    admin_menu_keyboard,
    admin_order_status_keyboard,
    admin_orders_keyboard,
    admin_products_keyboard,
    back_to_admin_keyboard,
    cart_keyboard,
    categories_keyboard,
    contact_keyboard,
    order_confirm_keyboard,
    payment_keyboard,
    product_keyboard,
    shipping_keyboard,
    skip_keyboard,
)
from states import BroadcastStates, CheckoutStates, ProductStates, SearchStates

logger = logging.getLogger(__name__)
router = Router(name="pastry-shop")


def money(value: int) -> str:
    return f"{int(value):,}".replace(",", " ") + " so‘m"


def is_admin(user_id: int, settings: Settings) -> bool:
    return user_id in settings.admin_ids


def product_caption(product: dict[str, Any]) -> str:
    text = (
        f"🧁 <b>{escape(str(product['name']))}</b>\n"
        f"📂 Kategoriya: {escape(str(product['category']))}\n"
        f"💰 Narxi: <b>{money(product['price'])}</b>"
    )
    if product.get("description"):
        text += f"\n\n{escape(str(product['description']))}"
    return text


def cart_text(items: list[dict[str, Any]]) -> str:
    if not items:
        return "🛒 Savatingiz hozircha bo‘sh. Katalogdan pishiriqlarni tanlang."
    lines = ["🛒 <b>Sizning savatingiz</b>", ""]
    total = 0
    for index, item in enumerate(items, start=1):
        subtotal = int(item["subtotal"])
        total += subtotal
        lines.append(
            f"{index}. {escape(str(item['name']))} — {item['quantity']} dona × {money(item['price'])} = <b>{money(subtotal)}</b>"
        )
    lines.extend(["", f"Jami: <b>{money(total)}</b>"])
    return "\n".join(lines)


def order_text(order: dict[str, Any], include_items: bool = True) -> str:
    lines = [
        f"📦 <b>Buyurtma #{order['id']}</b>",
        f"👤 Mijoz: {escape(str(order['full_name']))}",
        f"📞 Telefon: {escape(str(order['phone']))}",
        f"🚚 Olish usuli: {escape(str(order['delivery_method']))}",
    ]
    if order.get("address"):
        lines.append(f"📍 Manzil: {escape(str(order['address']))}")
    lines.append(f"💳 To‘lov: {escape(str(order['payment_method']))}")
    if order.get("note"):
        lines.append(f"📝 Izoh: {escape(str(order['note']))}")
    if include_items:
        lines.extend(["", "<b>Mahsulotlar:</b>"])
        for item in order.get("items", []):
            lines.append(
                f"• {escape(str(item['product_name']))} — {item['quantity']} × {money(item['unit_price'])} = {money(item['subtotal'])}"
            )
    lines.extend(["", f"💰 <b>Jami: {money(order['total'])}</b>", f"📌 Holati: <b>{escape(str(order['status']))}</b>"])
    return "\n".join(lines)


async def send_cart(message: Message, db: Database, user_id: int) -> None:
    items = await db.get_cart(user_id)
    await message.answer(cart_text(items), reply_markup=cart_keyboard(items), parse_mode=ParseMode.HTML)


async def notify_admins(bot: Bot, settings: Settings, text: str, reply_markup=None) -> None:
    if not settings.admin_ids:
        logger.warning("ADMIN_IDS sozlanmagan: adminlarga xabar yuborilmadi.")
        return
    for admin_id in settings.admin_ids:
        try:
            await bot.send_message(admin_id, text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        except Exception:
            logger.exception("Admin %s ga xabar yuborilmadi", admin_id)


def setup_dispatcher(settings: Settings, db: Database) -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())

    @router.message(CommandStart())
    async def start(message: Message, state: FSMContext) -> None:
        await state.clear()
        user = message.from_user
        if not user:
            return
        await db.save_user(user.id, user.full_name, user.username)
        welcome = (
            f"Assalomu alaykum, {escape(user.first_name)}! 👋\n\n"
            f"<b>{escape(settings.shop_name)}</b> botiga xush kelibsiz. Bu yerda pishiriqlarni ko‘rib, "
            "savatga qo‘shishingiz va buyurtma berishingiz mumkin.\n\n"
            "Kerakli bo‘limni tanlang:"
        )
        await message.answer(welcome, reply_markup=MAIN_MENU, parse_mode=ParseMode.HTML)

    @router.message(Command("help"))
    async def help_command(message: Message) -> None:
        await message.answer(
            "🧁 Pishiriqlar — katalogni ochadi\n"
            "🛒 Savatim — savatdagi mahsulotlarni ko‘rsatadi\n"
            "📦 Buyurtmalarim — buyurtmalaringiz tarixini ko‘rsatadi\n"
            "📞 Aloqa — do‘kon bilan bog‘lanish\n"
            "/cancel — joriy amalni bekor qilish\n"
            "/whoami — Telegram ID raqamingizni ko‘rish",
            reply_markup=MAIN_MENU,
        )

    @router.message(Command("whoami"))
    async def whoami(message: Message) -> None:
        if message.from_user:
            await message.answer(f"Sizning Telegram ID: <code>{message.from_user.id}</code>", parse_mode=ParseMode.HTML)

    @router.message(Command("cancel"))
    @router.message(F.text == "❌ Bekor qilish")
    async def cancel_any(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer("Amal bekor qilindi. Bosh menyudan davom etishingiz mumkin.", reply_markup=MAIN_MENU)

    @router.message(F.text == "🧁 Pishiriqlar")
    async def show_catalog(message: Message) -> None:
        categories = await db.get_categories()
        if not categories:
            await message.answer(
                "Hozircha katalogga pishiriqlar qo‘shilmagan. Tez orada yangilanadi! 😊",
                reply_markup=MAIN_MENU,
            )
            return
        await message.answer("Qaysi bo‘limni ko‘rmoqchisiz?", reply_markup=categories_keyboard(categories))

    @router.callback_query(F.data == "catalog:open")
    async def catalog_open(callback: CallbackQuery) -> None:
        categories = await db.get_categories()
        if not categories:
            await callback.answer("Katalog hozircha bo‘sh.", show_alert=True)
            return
        await callback.message.answer("Qaysi bo‘limni ko‘rmoqchisiz?", reply_markup=categories_keyboard(categories))
        await callback.answer()

    @router.message(F.text == "🔎 Qidirish")
    async def search_start(message: Message, state: FSMContext) -> None:
        await state.clear()
        await state.set_state(SearchStates.query)
        await message.answer("Qidirayotgan pishirig‘ingiz nomi yoki kategoriyasini yozing. /cancel — bekor qilish")

    @router.message(SearchStates.query)
    async def search_query(message: Message, state: FSMContext) -> None:
        query_text = (message.text or "").strip()
        if len(query_text) < 2 or len(query_text) > 60:
            await message.answer("Qidiruv matni 2–60 belgi bo‘lishi kerak. Qayta yuboring.")
            return
        products = await db.search_products(query_text)
        await state.clear()
        if not products:
            await message.answer("So‘rovingiz bo‘yicha mahsulot topilmadi. Boshqa so‘z bilan urinib ko‘ring.", reply_markup=MAIN_MENU)
            return
        await message.answer(f"🔎 Qidiruv natijalari: {len(products)} ta", reply_markup=MAIN_MENU)
        for product in products:
            if product.get("photo_file_id"):
                await message.answer_photo(
                    photo=product["photo_file_id"],
                    caption=product_caption(product),
                    reply_markup=product_keyboard(int(product["id"])),
                    parse_mode=ParseMode.HTML,
                )
            else:
                await message.answer(
                    product_caption(product),
                    reply_markup=product_keyboard(int(product["id"])),
                    parse_mode=ParseMode.HTML,
                )

    @router.callback_query(F.data == "catalog:all")
    async def catalog_all(callback: CallbackQuery) -> None:
        products = await db.get_products()
        if not products:
            await callback.answer("Hozircha mahsulot yo‘q.", show_alert=True)
            return
        await callback.answer()
        await callback.message.answer(f"🍰 <b>Barcha pishiriqlar ({len(products)} ta)</b>", parse_mode=ParseMode.HTML)
        for product in products[:30]:
            if product.get("photo_file_id"):
                await callback.message.answer_photo(
                    photo=product["photo_file_id"],
                    caption=product_caption(product),
                    reply_markup=product_keyboard(int(product["id"])),
                    parse_mode=ParseMode.HTML,
                )
            else:
                await callback.message.answer(
                    product_caption(product),
                    reply_markup=product_keyboard(int(product["id"])),
                    parse_mode=ParseMode.HTML,
                )
        if len(products) > 30:
            await callback.message.answer("Ko‘proq mahsulotlarni ko‘rish uchun katalog bo‘limlaridan foydalaning.")

    @router.callback_query(F.data.startswith("catalog:cat:"))
    async def catalog_category(callback: CallbackQuery) -> None:
        category_index = int(callback.data.rsplit(":", 1)[1])
        categories = await db.get_categories()
        if category_index < 0 or category_index >= len(categories):
            await callback.answer("Kategoriya topilmadi. Katalogni qayta oching.", show_alert=True)
            return
        category = categories[category_index]
        products = await db.get_products(category=category)
        if not products:
            await callback.answer("Bu bo‘limda hozircha mahsulot yo‘q.", show_alert=True)
            return
        await callback.answer()
        await callback.message.answer(f"📂 <b>{escape(category)}</b>", parse_mode=ParseMode.HTML)
        for product in products[:30]:
            if product.get("photo_file_id"):
                await callback.message.answer_photo(
                    photo=product["photo_file_id"],
                    caption=product_caption(product),
                    reply_markup=product_keyboard(int(product["id"])),
                    parse_mode=ParseMode.HTML,
                )
            else:
                await callback.message.answer(
                    product_caption(product),
                    reply_markup=product_keyboard(int(product["id"])),
                    parse_mode=ParseMode.HTML,
                )

    @router.callback_query(F.data.startswith("product:add:"))
    async def add_product_to_cart(callback: CallbackQuery) -> None:
        product_id = int(callback.data.rsplit(":", 1)[1])
        user_id = callback.from_user.id
        current_cart = await db.get_cart(user_id)
        if len(current_cart) >= 20 and not any(int(item["id"]) == product_id for item in current_cart):
            await callback.answer("Savatda ko‘pi bilan 20 xil mahsulot bo‘lishi mumkin.", show_alert=True)
            return
        success = await db.add_to_cart(user_id, product_id)
        if success:
            await callback.answer("Mahsulot savatga qo‘shildi! 🛒")
        else:
            await callback.answer("Bu mahsulot hozir sotuvda yo‘q.", show_alert=True)

    @router.message(F.text == "🛒 Savatim")
    async def cart_message(message: Message) -> None:
        await send_cart(message, db, message.from_user.id)

    @router.callback_query(F.data == "cart:open")
    async def cart_callback(callback: CallbackQuery) -> None:
        await send_cart(callback.message, db, callback.from_user.id)
        await callback.answer()

    @router.callback_query(F.data.startswith("cart:inc:"))
    async def cart_increment(callback: CallbackQuery) -> None:
        product_id = int(callback.data.rsplit(":", 1)[1])
        await db.change_cart_quantity(callback.from_user.id, product_id, 1)
        items = await db.get_cart(callback.from_user.id)
        await callback.message.edit_text(cart_text(items), reply_markup=cart_keyboard(items), parse_mode=ParseMode.HTML)
        await callback.answer("Miqdor oshirildi")

    @router.callback_query(F.data.startswith("cart:dec:"))
    async def cart_decrement(callback: CallbackQuery) -> None:
        product_id = int(callback.data.rsplit(":", 1)[1])
        await db.change_cart_quantity(callback.from_user.id, product_id, -1)
        items = await db.get_cart(callback.from_user.id)
        await callback.message.edit_text(cart_text(items), reply_markup=cart_keyboard(items), parse_mode=ParseMode.HTML)
        await callback.answer()

    @router.callback_query(F.data.startswith("cart:rm:"))
    async def cart_remove(callback: CallbackQuery) -> None:
        product_id = int(callback.data.rsplit(":", 1)[1])
        await db.remove_from_cart(callback.from_user.id, product_id)
        items = await db.get_cart(callback.from_user.id)
        await callback.message.edit_text(cart_text(items), reply_markup=cart_keyboard(items), parse_mode=ParseMode.HTML)
        await callback.answer("Mahsulot savatdan olindi")

    @router.callback_query(F.data == "cart:clear")
    async def cart_clear(callback: CallbackQuery) -> None:
        await db.clear_cart(callback.from_user.id)
        items: list[dict[str, Any]] = []
        await callback.message.edit_text(cart_text(items), reply_markup=cart_keyboard(items), parse_mode=ParseMode.HTML)
        await callback.answer("Savat tozalandi")

    @router.callback_query(F.data == "noop")
    async def noop(callback: CallbackQuery) -> None:
        await callback.answer()

    @router.callback_query(F.data == "checkout:start")
    async def checkout_start(callback: CallbackQuery, state: FSMContext) -> None:
        items = await db.get_cart(callback.from_user.id)
        if not items:
            await callback.answer("Buyurtma berish uchun avval savatga mahsulot qo‘shing.", show_alert=True)
            return
        await state.clear()
        await state.set_state(CheckoutStates.phone)
        await callback.message.answer(
            "Buyurtmani rasmiylashtirish uchun telefon raqamingizni yuboring. Tugma orqali kontaktni ulashishingiz yoki raqamni yozishingiz mumkin.",
            reply_markup=contact_keyboard(),
        )
        await callback.answer()

    @router.message(CheckoutStates.phone)
    async def checkout_phone(message: Message, state: FSMContext) -> None:
        if message.text == "❌ Bekor qilish":
            await state.clear()
            await message.answer("Buyurtma bekor qilindi.", reply_markup=MAIN_MENU)
            return
        if message.contact:
            if message.contact.user_id and message.contact.user_id != message.from_user.id:
                await message.answer("Iltimos, o‘zingizning telefon raqamingizni yuboring.")
                return
            phone = message.contact.phone_number
        elif message.text:
            phone = message.text.strip()
        else:
            await message.answer("Telefon raqamingizni kontakt yoki matn ko‘rinishida yuboring.")
            return
        compact = phone.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
        digits = compact[1:] if compact.startswith("+") else compact
        if not digits.isdigit() or len(digits) < 7 or len(digits) > 15:
            await message.answer("Telefon raqam formati noto‘g‘ri ko‘rinadi. Qayta yuboring, masalan: +998901234567.")
            return
        await state.update_data(phone=phone)
        await state.set_state(CheckoutStates.shipping)
        await message.answer("Buyurtmani qanday olasiz?", reply_markup=shipping_keyboard())

    @router.message(CheckoutStates.shipping)
    async def checkout_shipping(message: Message, state: FSMContext) -> None:
        if message.text == "🚚 Yetkazib berish":
            await state.update_data(delivery_method="Yetkazib berish")
            await state.set_state(CheckoutStates.address)
            await message.answer("Yetkazib berish manzilini to‘liq yozing:", reply_markup=skip_keyboard())
        elif message.text == "🏃 O‘zim olib ketaman":
            await state.update_data(delivery_method="O‘zim olib ketaman", address="")
            await state.set_state(CheckoutStates.payment)
            await message.answer("Qanday to‘lov qilasiz?", reply_markup=payment_keyboard())
        else:
            await message.answer("Iltimos, tugmalardan birini tanlang.", reply_markup=shipping_keyboard())

    @router.message(CheckoutStates.address)
    async def checkout_address(message: Message, state: FSMContext) -> None:
        if not message.text:
            await message.answer("Manzilni matn ko‘rinishida yuboring.")
            return
        address = message.text.strip()
        if address == "⏭ O‘tkazib yuborish":
            await message.answer("Yetkazib berish uchun manzil kerak. Iltimos, manzilni yuboring.")
            return
        if len(address) < 5 or len(address) > 500:
            await message.answer("Manzil kamida 5 ta, ko‘pi bilan 500 ta belgidan iborat bo‘lsin.")
            return
        await state.update_data(address=address)
        await state.set_state(CheckoutStates.payment)
        await message.answer("Qanday to‘lov qilasiz?", reply_markup=payment_keyboard())

    @router.message(CheckoutStates.payment)
    async def checkout_payment(message: Message, state: FSMContext) -> None:
        payment_map = {
            "💵 Naqd pul": "Naqd pul",
            "💳 Karta (operator bilan kelishiladi)": "Karta orqali (operator bilan kelishiladi)",
        }
        if message.text not in payment_map:
            await message.answer("Iltimos, to‘lov turini tugmalardan tanlang.", reply_markup=payment_keyboard())
            return
        await state.update_data(payment_method=payment_map[message.text])
        await state.set_state(CheckoutStates.note)
        await message.answer("Buyurtmaga qo‘shimcha izoh qoldirasizmi? Bo‘lmasa, o‘tkazib yuboring.", reply_markup=skip_keyboard())

    @router.message(CheckoutStates.note)
    async def checkout_note(message: Message, state: FSMContext) -> None:
        if not message.text:
            await message.answer("Izohni matn ko‘rinishida yuboring yoki o‘tkazib yuboring.")
            return
        note = "" if message.text == "⏭ O‘tkazib yuborish" else message.text.strip()
        if len(note) > 500:
            await message.answer("Izoh 500 belgidan oshmasin.")
            return
        await state.update_data(note=note)
        data = await state.get_data()
        items = await db.get_cart(message.from_user.id)
        if not items:
            await state.clear()
            await message.answer("Savatingiz bo‘shab qolgan. Katalogdan qaytadan tanlang.", reply_markup=MAIN_MENU)
            return
        subtotal = sum(int(item["subtotal"]) for item in items)
        fee = settings.delivery_fee if data.get("delivery_method") == "Yetkazib berish" else 0
        lines = ["🧾 <b>Buyurtmani tekshiring</b>", ""]
        for item in items:
            lines.append(f"• {item['name']} — {item['quantity']} dona = {money(item['subtotal'])}")
        lines.extend([
            "",
            f"Telefon: {escape(str(data.get('phone', '')))}",
            f"Olish usuli: {escape(str(data.get('delivery_method', '')))}",
        ])
        if data.get("address"):
            lines.append(f"Manzil: {escape(str(data['address']))}")
        lines.append(f"To‘lov: {escape(str(data.get('payment_method', '')))}")
        if note:
            lines.append(f"Izoh: {escape(note)}")
        lines.append(f"Mahsulotlar: {money(subtotal)}")
        if fee:
            lines.append(f"Yetkazib berish: {money(fee)}")
        lines.extend(["", f"<b>Jami: {money(subtotal + fee)}</b>", "", "Tasdiqlaysizmi?"])
        await state.set_state(CheckoutStates.confirm)
        await message.answer("\n".join(lines), reply_markup=MAIN_MENU, parse_mode=ParseMode.HTML)
        await message.answer("Quyidagi tugma orqali buyurtmani yuboring:", reply_markup=order_confirm_keyboard())

    @router.callback_query(F.data == "checkout:confirm")
    async def checkout_confirm(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
        if await state.get_state() != CheckoutStates.confirm.state:
            await callback.answer("Buyurtma jarayoni topilmadi. Savatdan qayta boshlang.", show_alert=True)
            return
        data = await state.get_data()
        result = await db.create_order(
            user_id=callback.from_user.id,
            username=callback.from_user.username,
            full_name=callback.from_user.full_name,
            phone=data["phone"],
            delivery_method=data["delivery_method"],
            address=data.get("address", ""),
            payment_method=data["payment_method"],
            note=data.get("note", ""),
            delivery_fee=settings.delivery_fee,
        )
        await state.clear()
        if not result:
            await callback.answer("Savatingiz bo‘sh. Buyurtma yaratilmadi.", show_alert=True)
            await callback.message.answer("Katalogdan mahsulot tanlashingiz mumkin.", reply_markup=MAIN_MENU)
            return
        order_id, _ = result
        order = await db.get_order(order_id)
        await callback.answer("Buyurtmangiz qabul qilindi!")
        await callback.message.answer(
            f"🎉 Rahmat! Buyurtmangiz qabul qilindi.\n\n{order_text(order)}\n\nOperatorimiz siz bilan bog‘lanadi.",
            reply_markup=MAIN_MENU,
            parse_mode=ParseMode.HTML,
        )
        await notify_admins(
            bot,
            settings,
            "🆕 <b>Yangi buyurtma keldi!</b>\n\n" + order_text(order),
            reply_markup=admin_order_status_keyboard(order_id),
        )

    @router.callback_query(F.data == "checkout:cancel")
    async def checkout_cancel(callback: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await callback.message.answer("Buyurtma rasmiylashtirish bekor qilindi.", reply_markup=MAIN_MENU)
        await callback.answer()

    @router.message(F.text == "📦 Buyurtmalarim")
    async def my_orders(message: Message) -> None:
        orders = await db.get_user_orders(message.from_user.id)
        if not orders:
            await message.answer("Siz hali buyurtma bermagansiz.", reply_markup=MAIN_MENU)
            return
        lines = ["📦 <b>Oxirgi buyurtmalaringiz</b>", ""]
        for order in orders:
            lines.append(
                f"#{order['id']} · {order['created_at']}\n"
                f"💰 {money(order['total'])} · Holati: <b>{order['status']}</b>"
            )
        await message.answer("\n\n".join(lines), reply_markup=MAIN_MENU, parse_mode=ParseMode.HTML)

    @router.message(F.text == "📞 Aloqa")
    async def contact_info(message: Message) -> None:
        text = f"📞 <b>{escape(settings.shop_name)} bilan aloqa</b>\n"
        if settings.shop_phone:
            text += f"Telefon: {escape(settings.shop_phone)}\n"
        text += "Savol yoki buyurtma bo‘yicha shu bot orqali ham yozishingiz mumkin."
        await message.answer(text, reply_markup=MAIN_MENU, parse_mode=ParseMode.HTML)

    @router.message(Command("admin"))
    async def admin_command(message: Message, state: FSMContext) -> None:
        if not is_admin(message.from_user.id, settings):
            await message.answer("Bu bo‘lim faqat adminlar uchun.")
            return
        await state.clear()
        await message.answer("🛠 <b>Admin paneli</b>", reply_markup=admin_menu_keyboard(), parse_mode=ParseMode.HTML)

    @router.message(F.text == "🛠 Admin paneli")
    async def admin_text_button(message: Message) -> None:
        if is_admin(message.from_user.id, settings):
            await message.answer("🛠 <b>Admin paneli</b>", reply_markup=admin_menu_keyboard(), parse_mode=ParseMode.HTML)

    @router.callback_query(F.data == "menu")
    async def back_to_menu(callback: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await callback.message.answer("Bosh menyu:", reply_markup=MAIN_MENU)
        await callback.answer()

    @router.callback_query(F.data.startswith("admin:"))
    async def admin_callbacks(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
        user_id = callback.from_user.id
        if not is_admin(user_id, settings):
            await callback.answer("Ruxsat yo‘q.", show_alert=True)
            return
        data = callback.data
        await callback.answer()

        if data == "admin:home":
            await state.clear()
            await callback.message.answer("🛠 <b>Admin paneli</b>", reply_markup=admin_menu_keyboard(), parse_mode=ParseMode.HTML)
        elif data == "admin:add_product":
            await state.clear()
            await state.set_state(ProductStates.name)
            await callback.message.answer("Yangi pishiriq nomini yuboring (2–60 belgi). /cancel — bekor qilish")
        elif data == "admin:products":
            products = await db.get_products(active_only=False)
            if not products:
                await callback.message.answer("Hozircha mahsulot qo‘shilmagan.", reply_markup=back_to_admin_keyboard())
            else:
                await callback.message.answer(
                    "Mahsulot faolligini o‘zgartirish uchun tugmani bosing. 🟢 — sotuvda, 🔴 — yashirilgan.",
                    reply_markup=admin_products_keyboard(products),
                )
        elif data.startswith("admin:toggle:"):
            product_id = int(data.rsplit(":", 1)[1])
            product = await db.get_product(product_id, active_only=False)
            if product:
                await db.set_product_active(product_id, not bool(product["is_active"]))
            products = await db.get_products(active_only=False)
            await callback.message.answer("Mahsulot holati yangilandi.", reply_markup=admin_products_keyboard(products))
        elif data.startswith("admin:price:"):
            product_id = int(data.rsplit(":", 1)[1])
            product = await db.get_product(product_id, active_only=False)
            if not product:
                await callback.message.answer("Mahsulot topilmadi.")
            else:
                await state.clear()
                await state.update_data(edit_product_id=product_id)
                await state.set_state(ProductStates.edit_price)
                await callback.message.answer(
                    f"{escape(str(product['name']))} uchun yangi narxni so‘mda raqam bilan yuboring."
                )
        elif data == "admin:orders":
            orders = await db.get_recent_orders()
            if not orders:
                await callback.message.answer("Hozircha buyurtmalar yo‘q.", reply_markup=back_to_admin_keyboard())
            else:
                await callback.message.answer("Oxirgi buyurtmalar:", reply_markup=admin_orders_keyboard(orders))
        elif data.startswith("admin:order:"):
            order_id = int(data.rsplit(":", 1)[1])
            order = await db.get_order(order_id)
            if not order:
                await callback.message.answer("Buyurtma topilmadi.", reply_markup=back_to_admin_keyboard())
            else:
                await callback.message.answer(
                    order_text(order),
                    reply_markup=admin_order_status_keyboard(order_id),
                    parse_mode=ParseMode.HTML,
                )
        elif data.startswith("admin:status:"):
            _, _, raw_id, status_key = data.split(":", 3)
            order_id = int(raw_id)
            status = STATUS_CALLBACKS.get(status_key)
            if not status:
                await callback.message.answer("Noto‘g‘ri holat.")
                return
            updated = await db.update_order_status(order_id, status)
            if not updated:
                await callback.message.answer("Buyurtma topilmadi.")
                return
            order = await db.get_order(order_id)
            await callback.message.answer(
                f"Buyurtma #{order_id} holati yangilandi: <b>{status}</b>", parse_mode=ParseMode.HTML
            )
            try:
                await bot.send_message(
                    order["user_id"],
                    f"📦 Buyurtmangiz #{order_id} holati yangilandi: <b>{status}</b>",
                    parse_mode=ParseMode.HTML,
                )
            except Exception:
                logger.exception("Buyurtma holati mijozga yuborilmadi: %s", order_id)
        elif data == "admin:stats":
            stats = await db.get_stats()
            stats_text = (
                "📊 <b>Do‘kon statistikasi</b>\n\n"
                f"👥 Mijozlar: {stats['users']}\n"
                f"🧁 Faol mahsulotlar: {stats['products']}\n"
                f"📦 Buyurtmalar: {stats['orders']}\n"
                f"🆕 Yangi buyurtmalar: {stats['new_orders']}\n"
                f"💰 Bekor qilinmagan buyurtmalar summasi: {money(stats['revenue'])}"
            )
            await callback.message.answer(stats_text, reply_markup=back_to_admin_keyboard(), parse_mode=ParseMode.HTML)
        elif data == "admin:broadcast":
            await state.clear()
            await state.set_state(BroadcastStates.message)
            await callback.message.answer("Barcha bot foydalanuvchilariga yuboriladigan xabarni matn ko‘rinishida yuboring. /cancel — bekor qilish")

    @router.message(ProductStates.edit_price)
    async def product_edit_price(message: Message, state: FSMContext) -> None:
        if not is_admin(message.from_user.id, settings):
            await state.clear()
            return
        raw_price = (message.text or "").replace(" ", "").strip()
        if not raw_price.isdigit() or int(raw_price) <= 0 or int(raw_price) > 1_000_000_000:
            await message.answer("Narx musbat raqam bo‘lishi kerak. Masalan: 45000")
            return
        data = await state.get_data()
        updated = await db.update_product_price(int(data["edit_product_id"]), int(raw_price))
        await state.clear()
        await message.answer("✅ Mahsulot narxi yangilandi." if updated else "Mahsulot topilmadi.")
        products = await db.get_products(active_only=False)
        await message.answer("Mahsulotlar:", reply_markup=admin_products_keyboard(products))

    @router.message(ProductStates.name)
    async def product_name(message: Message, state: FSMContext) -> None:
        if not is_admin(message.from_user.id, settings):
            await state.clear()
            return
        value = (message.text or "").strip()
        if len(value) < 2 or len(value) > 60:
            await message.answer("Nom 2–60 belgi bo‘lishi kerak. Qayta yuboring.")
            return
        await state.update_data(name=value)
        await state.set_state(ProductStates.category)
        await message.answer("Mahsulot kategoriyasini yuboring (masalan: Tortlar, Piroglar, Pechenye).")

    @router.message(ProductStates.category)
    async def product_category(message: Message, state: FSMContext) -> None:
        value = (message.text or "").strip()
        if len(value) < 2 or len(value) > 32:
            await message.answer("Kategoriya 2–32 belgi bo‘lishi kerak. Qayta yuboring.")
            return
        await state.update_data(category=value)
        await state.set_state(ProductStates.description)
        await message.answer("Mahsulot haqida qisqacha ma’lumot yuboring (yoki '-' yozing).")

    @router.message(ProductStates.description)
    async def product_description(message: Message, state: FSMContext) -> None:
        value = (message.text or "").strip()
        if len(value) > 700:
            await message.answer("Tavsif 700 belgidan oshmasin.")
            return
        await state.update_data(description="" if value == "-" else value)
        await state.set_state(ProductStates.price)
        await message.answer("Narxini faqat raqam bilan yuboring (so‘mda, masalan 45000).")

    @router.message(ProductStates.price)
    async def product_price(message: Message, state: FSMContext) -> None:
        value = (message.text or "").replace(" ", "").strip()
        if not value.isdigit() or int(value) <= 0 or int(value) > 1_000_000_000:
            await message.answer("Narx musbat raqam bo‘lishi kerak. Masalan: 45000")
            return
        await state.update_data(price=int(value))
        await state.set_state(ProductStates.photo)
        await message.answer("Mahsulot rasmini yuboring yoki rasm bo‘lmasa '-' yozing.")

    @router.message(ProductStates.photo)
    async def product_photo(message: Message, state: FSMContext) -> None:
        photo_id = None
        if message.photo:
            photo_id = message.photo[-1].file_id
        elif message.text and message.text.strip() == "-":
            photo_id = None
        else:
            await message.answer("Rasm yuboring yoki rasm qo‘shmaslik uchun '-' yozing.")
            return
        data = await state.get_data()
        product_id = await db.add_product(
            name=data["name"],
            category=data["category"],
            description=data["description"],
            price=data["price"],
            photo_file_id=photo_id,
        )
        await state.clear()
        await message.answer(
            f"✅ Mahsulot katalogga qo‘shildi!\nID: {product_id}\nNomi: {escape(str(data['name']))}\nNarxi: {money(data['price'])}",
            reply_markup=MAIN_MENU,
        )
        await message.answer("Admin paneli:", reply_markup=admin_menu_keyboard())

    @router.message(BroadcastStates.message)
    async def broadcast_message(message: Message, state: FSMContext, bot: Bot) -> None:
        if not is_admin(message.from_user.id, settings):
            await state.clear()
            return
        if not message.text:
            await message.answer("Hozircha faqat matnli xabar yuborish mumkin. Xabarni matn ko‘rinishida yuboring.")
            return
        recipients = await db.list_user_ids()
        sent = 0
        failed = 0
        for recipient_id in recipients:
            try:
                await bot.send_message(recipient_id, message.text, parse_mode=None)
                sent += 1
                await asyncio.sleep(0.05)
            except Exception:
                failed += 1
                logger.exception("Broadcast xabari yuborilmadi: %s", recipient_id)
        await state.clear()
        await message.answer(f"📣 Xabar yuborish yakunlandi.\nYuborildi: {sent}\nYuborilmadi: {failed}")
        await message.answer("Admin paneli:", reply_markup=admin_menu_keyboard())

    async def set_commands(bot: Bot) -> None:
        await bot.set_my_commands(
            [
                BotCommand(command="start", description="Botni ishga tushirish"),
                BotCommand(command="help", description="Yordam"),
                BotCommand(command="whoami", description="Telegram ID ni ko‘rish"),
                BotCommand(command="cancel", description="Joriy amalni bekor qilish"),
                BotCommand(command="admin", description="Admin paneli"),
            ]
        )

    dp.startup.register(set_commands)
    dp.include_router(router)
    return dp
