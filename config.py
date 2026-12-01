from __future__ import annotations

import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    admin_ids: frozenset[int]
    shop_name: str
    shop_phone: str
    delivery_fee: int
    database_path: str
    public_url: str | None
    webhook_secret: str

    @classmethod
    def from_env(cls) -> "Settings":
        token = os.getenv("BOT_TOKEN", "").strip()
        if not token:
            raise RuntimeError(
                "BOT_TOKEN topilmadi. .env fayliga yoki Render Environment bo'limiga bot tokenini kiriting."
            )

        raw_admin_ids = os.getenv("ADMIN_IDS", "")
        admin_ids: set[int] = set()
        for value in raw_admin_ids.split(","):
            value = value.strip()
            if not value:
                continue
            try:
                admin_ids.add(int(value))
            except ValueError as exc:
                raise RuntimeError(f"ADMIN_IDS ichida noto'g'ri Telegram ID: {value}") from exc

        try:
            delivery_fee = int(os.getenv("DELIVERY_FEE", "0").strip())
        except ValueError as exc:
            raise RuntimeError("DELIVERY_FEE butun son bo'lishi kerak.") from exc
        if delivery_fee < 0:
            raise RuntimeError("DELIVERY_FEE manfiy bo'lishi mumkin emas.")

        db_path = os.getenv("DATABASE_PATH", "shop.sqlite3").strip() or "shop.sqlite3"
        Path(db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)

        # Telegram accepts only A-Z, a-z, 0-9, '_' and '-' for webhook secret tokens.
        secret = os.getenv("WEBHOOK_SECRET", "").strip() or secrets.token_urlsafe(32)
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret):
            raise RuntimeError("WEBHOOK_SECRET faqat A-Z, a-z, 0-9, _ va - belgilaridan iborat bo'lishi kerak.")

        public_url = (os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")

        return cls(
            bot_token=token,
            admin_ids=frozenset(admin_ids),
            shop_name=os.getenv("SHOP_NAME", "Shirinliklar").strip() or "Shirinliklar",
            shop_phone=os.getenv("SHOP_PHONE", "").strip(),
            delivery_fee=delivery_fee,
            database_path=db_path,
            public_url=public_url or None,
            webhook_secret=secret,
        )
