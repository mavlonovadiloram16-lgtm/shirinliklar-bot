from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from hmac import compare_digest

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, Update
from fastapi import FastAPI, Header, HTTPException, Request

from bot_app import setup_dispatcher
from config import Settings
from database import Database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

settings = Settings.from_env()
database = Database(settings.database_path)
bot = Bot(
    token=settings.bot_token,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dispatcher = setup_dispatcher(settings, database)
webhook_url = f"{settings.public_url}/telegram/{settings.webhook_secret}" if settings.public_url else None


@asynccontextmanager
async def lifespan(_: FastAPI):
    await database.initialize()
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Botni ishga tushirish"),
            BotCommand(command="help", description="Yordam"),
            BotCommand(command="whoami", description="Telegram ID ni ko‘rish"),
            BotCommand(command="cancel", description="Joriy amalni bekor qilish"),
            BotCommand(command="admin", description="Admin paneli"),
        ]
    )
    if webhook_url:
        await bot.set_webhook(
            url=webhook_url,
            secret_token=settings.webhook_secret,
            allowed_updates=dispatcher.resolve_used_update_types(),
            drop_pending_updates=False,
        )
        logger.info("Telegram webhook sozlandi: %s/telegram/[hidden]", settings.public_url)
    else:
        logger.warning("PUBLIC_URL yoki RENDER_EXTERNAL_URL topilmadi; webhook sozlanmadi.")
    try:
        yield
    finally:
        await bot.session.close()


app = FastAPI(
    title=f"{settings.shop_name} Telegram Bot",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/")
async def root() -> dict[str, str]:
    return {"service": settings.shop_name, "status": "running", "message": "Telegram bot webhook serveri ishlayapti."}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/telegram/{secret}")
async def telegram_webhook(
    secret: str,
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict[str, bool]:
    if not compare_digest(secret, settings.webhook_secret):
        raise HTTPException(status_code=404, detail="Not found")
    if not x_telegram_bot_api_secret_token or not compare_digest(
        x_telegram_bot_api_secret_token, settings.webhook_secret
    ):
        raise HTTPException(status_code=403, detail="Invalid webhook secret")
    try:
        payload = await request.json()
        update = Update.model_validate(payload, context={"bot": bot})
        await dispatcher.feed_update(bot, update)
    except ValueError as exc:
        logger.warning("Noto‘g‘ri Telegram update formati: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid update") from exc
    except Exception:
        logger.exception("Telegram update qayta ishlanmadi")
        raise HTTPException(status_code=500, detail="Update processing failed")
    return {"ok": True}
