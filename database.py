from __future__ import annotations

from pathlib import Path
from typing import Any

import aiosqlite


class Database:
    """Async SQLite storage for products, carts, customers and orders."""

    def __init__(self, path: str = "shop.sqlite3") -> None:
        self.path = str(Path(path).expanduser())

    async def _connect(self) -> aiosqlite.Connection:
        db = await aiosqlite.connect(self.path, timeout=30)
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
        await db.execute("PRAGMA busy_timeout = 30000")
        return db

    async def initialize(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        db = await self._connect()
        try:
            await db.execute("PRAGMA journal_mode = WAL")
            await db.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    username TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    price INTEGER NOT NULL CHECK(price > 0),
                    photo_file_id TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS cart_items (
                    user_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity > 0),
                    PRIMARY KEY (user_id, product_id),
                    FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    delivery_method TEXT NOT NULL,
                    address TEXT NOT NULL DEFAULT '',
                    payment_method TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'Yangi',
                    total INTEGER NOT NULL CHECK(total >= 0),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS order_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL,
                    product_id INTEGER,
                    product_name TEXT NOT NULL,
                    unit_price INTEGER NOT NULL,
                    quantity INTEGER NOT NULL,
                    subtotal INTEGER NOT NULL,
                    FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_orders_user_id ON orders(user_id);
                CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
                CREATE INDEX IF NOT EXISTS idx_products_active ON products(is_active);
                """
            )
            await db.commit()
        finally:
            await db.close()

    async def save_user(self, user_id: int, full_name: str, username: str | None) -> None:
        db = await self._connect()
        try:
            await db.execute(
                """INSERT INTO users(user_id, full_name, username) VALUES(?, ?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET full_name=excluded.full_name, username=excluded.username""",
                (user_id, full_name, username),
            )
            await db.commit()
        finally:
            await db.close()

    async def list_user_ids(self) -> list[int]:
        db = await self._connect()
        try:
            cursor = await db.execute("SELECT user_id FROM users ORDER BY user_id")
            rows = await cursor.fetchall()
            return [int(row["user_id"]) for row in rows]
        finally:
            await db.close()

    async def add_product(
        self,
        name: str,
        category: str,
        description: str,
        price: int,
        photo_file_id: str | None = None,
    ) -> int:
        db = await self._connect()
        try:
            cursor = await db.execute(
                "INSERT INTO products(name, category, description, price, photo_file_id) VALUES(?, ?, ?, ?, ?)",
                (name.strip(), category.strip(), description.strip(), price, photo_file_id),
            )
            await db.commit()
            return int(cursor.lastrowid)
        finally:
            await db.close()

    async def get_categories(self) -> list[str]:
        db = await self._connect()
        try:
            cursor = await db.execute(
                "SELECT DISTINCT category FROM products WHERE is_active=1 ORDER BY category COLLATE NOCASE"
            )
            return [str(row["category"]) for row in await cursor.fetchall()]
        finally:
            await db.close()

    async def get_products(self, category: str | None = None, active_only: bool = True) -> list[dict[str, Any]]:
        db = await self._connect()
        try:
            sql = "SELECT * FROM products"
            clauses: list[str] = []
            params: list[Any] = []
            if active_only:
                clauses.append("is_active=1")
            if category is not None:
                clauses.append("category=?")
                params.append(category)
            if clauses:
                sql += " WHERE " + " AND ".join(clauses)
            sql += " ORDER BY category COLLATE NOCASE, name COLLATE NOCASE"
            cursor = await db.execute(sql, params)
            return [dict(row) for row in await cursor.fetchall()]
        finally:
            await db.close()

    async def search_products(self, query_text: str, limit: int = 30) -> list[dict[str, Any]]:
        term = f"%{query_text.strip()}%"
        db = await self._connect()
        try:
            cursor = await db.execute(
                """SELECT * FROM products WHERE is_active=1
                   AND (name LIKE ? OR category LIKE ? OR description LIKE ?)
                   ORDER BY name COLLATE NOCASE LIMIT ?""",
                (term, term, term, limit),
            )
            return [dict(row) for row in await cursor.fetchall()]
        finally:
            await db.close()

    async def update_product_price(self, product_id: int, price: int) -> bool:
        if price <= 0:
            raise ValueError("price must be positive")
        db = await self._connect()
        try:
            cursor = await db.execute("UPDATE products SET price=? WHERE id=?", (price, product_id))
            await db.commit()
            return cursor.rowcount > 0
        finally:
            await db.close()

    async def get_product(self, product_id: int, active_only: bool = True) -> dict[str, Any] | None:
        db = await self._connect()
        try:
            sql = "SELECT * FROM products WHERE id=?"
            if active_only:
                sql += " AND is_active=1"
            cursor = await db.execute(sql, (product_id,))
            row = await cursor.fetchone()
            return dict(row) if row else None
        finally:
            await db.close()

    async def set_product_active(self, product_id: int, is_active: bool) -> None:
        db = await self._connect()
        try:
            await db.execute("UPDATE products SET is_active=? WHERE id=?", (int(is_active), product_id))
            if not is_active:
                await db.execute("DELETE FROM cart_items WHERE product_id=?", (product_id,))
            await db.commit()
        finally:
            await db.close()

    async def delete_product(self, product_id: int) -> None:
        db = await self._connect()
        try:
            await db.execute("DELETE FROM cart_items WHERE product_id=?", (product_id,))
            await db.execute("DELETE FROM products WHERE id=?", (product_id,))
            await db.commit()
        finally:
            await db.close()

    async def add_to_cart(self, user_id: int, product_id: int, quantity: int = 1) -> bool:
        if quantity < 1:
            raise ValueError("quantity must be positive")
        db = await self._connect()
        try:
            cursor = await db.execute("SELECT id FROM products WHERE id=? AND is_active=1", (product_id,))
            if not await cursor.fetchone():
                return False
            cursor = await db.execute(
                "SELECT 1 FROM cart_items WHERE user_id=? AND product_id=?", (user_id, product_id)
            )
            already_in_cart = await cursor.fetchone() is not None
            if not already_in_cart:
                cursor = await db.execute("SELECT COUNT(*) AS count FROM cart_items WHERE user_id=?", (user_id,))
                cart_count = int((await cursor.fetchone())["count"])
                if cart_count >= 20:
                    return False
            await db.execute(
                """INSERT INTO cart_items(user_id, product_id, quantity) VALUES(?, ?, ?)
                   ON CONFLICT(user_id, product_id) DO UPDATE SET quantity=quantity + excluded.quantity""",
                (user_id, product_id, quantity),
            )
            await db.commit()
            return True
        finally:
            await db.close()

    async def change_cart_quantity(self, user_id: int, product_id: int, delta: int) -> None:
        db = await self._connect()
        try:
            cursor = await db.execute(
                "SELECT quantity FROM cart_items WHERE user_id=? AND product_id=?",
                (user_id, product_id),
            )
            row = await cursor.fetchone()
            if row:
                new_quantity = int(row["quantity"]) + delta
                if new_quantity <= 0:
                    await db.execute(
                        "DELETE FROM cart_items WHERE user_id=? AND product_id=?", (user_id, product_id)
                    )
                else:
                    await db.execute(
                        "UPDATE cart_items SET quantity=? WHERE user_id=? AND product_id=?",
                        (new_quantity, user_id, product_id),
                    )
            await db.commit()
        finally:
            await db.close()

    async def remove_from_cart(self, user_id: int, product_id: int) -> None:
        db = await self._connect()
        try:
            await db.execute("DELETE FROM cart_items WHERE user_id=? AND product_id=?", (user_id, product_id))
            await db.commit()
        finally:
            await db.close()

    async def clear_cart(self, user_id: int) -> None:
        db = await self._connect()
        try:
            await db.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
            await db.commit()
        finally:
            await db.close()

    async def get_cart(self, user_id: int) -> list[dict[str, Any]]:
        db = await self._connect()
        try:
            cursor = await db.execute(
                """SELECT p.id, p.name, p.category, p.price, p.photo_file_id, c.quantity,
                          (p.price * c.quantity) AS subtotal
                   FROM cart_items c JOIN products p ON p.id=c.product_id
                   WHERE c.user_id=? AND p.is_active=1 ORDER BY p.name COLLATE NOCASE""",
                (user_id,),
            )
            return [dict(row) for row in await cursor.fetchall()]
        finally:
            await db.close()

    async def create_order(
        self,
        user_id: int,
        username: str | None,
        full_name: str,
        phone: str,
        delivery_method: str,
        address: str,
        payment_method: str,
        note: str,
        delivery_fee: int = 0,
    ) -> tuple[int, int] | None:
        """Atomically create an order from the current cart. Returns (order_id, total)."""
        db = await self._connect()
        try:
            await db.execute("BEGIN IMMEDIATE")
            cursor = await db.execute(
                """SELECT p.id, p.name, p.price, c.quantity
                   FROM cart_items c JOIN products p ON p.id=c.product_id
                   WHERE c.user_id=? AND p.is_active=1""",
                (user_id,),
            )
            items = await cursor.fetchall()
            if not items:
                await db.rollback()
                return None

            products_total = sum(int(item["price"]) * int(item["quantity"]) for item in items)
            final_fee = delivery_fee if delivery_method == "Yetkazib berish" else 0
            total = products_total + final_fee
            cursor = await db.execute(
                """INSERT INTO orders(user_id, username, full_name, phone, delivery_method, address,
                                     payment_method, note, total)
                   VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, username, full_name, phone, delivery_method, address, payment_method, note, total),
            )
            order_id = int(cursor.lastrowid)
            await db.executemany(
                """INSERT INTO order_items(order_id, product_id, product_name, unit_price, quantity, subtotal)
                   VALUES(?, ?, ?, ?, ?, ?)""",
                [
                    (
                        order_id,
                        int(item["id"]),
                        str(item["name"]),
                        int(item["price"]),
                        int(item["quantity"]),
                        int(item["price"]) * int(item["quantity"]),
                    )
                    for item in items
                ],
            )
            await db.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
            await db.commit()
            return order_id, total
        except Exception:
            await db.rollback()
            raise
        finally:
            await db.close()

    async def get_order(self, order_id: int) -> dict[str, Any] | None:
        db = await self._connect()
        try:
            cursor = await db.execute("SELECT * FROM orders WHERE id=?", (order_id,))
            order = await cursor.fetchone()
            if not order:
                return None
            result = dict(order)
            cursor = await db.execute(
                "SELECT * FROM order_items WHERE order_id=? ORDER BY id", (order_id,)
            )
            result["items"] = [dict(row) for row in await cursor.fetchall()]
            return result
        finally:
            await db.close()

    async def get_user_orders(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        db = await self._connect()
        try:
            cursor = await db.execute(
                "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)
            )
            return [dict(row) for row in await cursor.fetchall()]
        finally:
            await db.close()

    async def get_recent_orders(self, limit: int = 15) -> list[dict[str, Any]]:
        db = await self._connect()
        try:
            cursor = await db.execute("SELECT * FROM orders ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(row) for row in await cursor.fetchall()]
        finally:
            await db.close()

    async def update_order_status(self, order_id: int, status: str) -> bool:
        db = await self._connect()
        try:
            cursor = await db.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
            await db.commit()
            return cursor.rowcount > 0
        finally:
            await db.close()

    async def get_stats(self) -> dict[str, int]:
        db = await self._connect()
        try:
            cursor = await db.execute(
                """SELECT COUNT(*) AS orders_count,
                          COALESCE(SUM(CASE WHEN status != 'Bekor qilindi' THEN total ELSE 0 END), 0) AS revenue,
                          SUM(CASE WHEN status='Yangi' THEN 1 ELSE 0 END) AS new_orders
                   FROM orders"""
            )
            row = await cursor.fetchone()
            cursor = await db.execute("SELECT COUNT(*) AS count FROM products WHERE is_active=1")
            products_row = await cursor.fetchone()
            cursor = await db.execute("SELECT COUNT(*) AS count FROM users")
            users_row = await cursor.fetchone()
            return {
                "orders": int(row["orders_count"] or 0),
                "revenue": int(row["revenue"] or 0),
                "new_orders": int(row["new_orders"] or 0),
                "products": int(products_row["count"] or 0),
                "users": int(users_row["count"] or 0),
            }
        finally:
            await db.close()
