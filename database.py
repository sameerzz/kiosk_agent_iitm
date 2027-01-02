import sqlite3
from contextlib import closing
from difflib import SequenceMatcher
from pathlib import Path

DB = Path(__file__).parent / "kiosk.sqlite3"


def find_products(names: list[str]) -> list[dict]:
    with closing(sqlite3.connect(DB)) as db:
        products = db.execute("SELECT product_id, name FROM products ORDER BY name").fetchall()

    matches = []
    for requested in names:
        query = requested.strip().lower()
        score, product_id, product = max(
            ((SequenceMatcher(None, title.lower(), query).ratio(), pid, title)
             for pid, title in products),
            default=(0, None, None),
        )
        matches.append({
            "requested": requested,
            "product_id": product_id if score >= 0.7 else None,
            "product_name": product if score >= 0.7 else None,
            "score": round(score, 4),
        })
    return matches


def list_available_products() -> list[dict]:
    with closing(sqlite3.connect(DB)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT product_id, name, price_paise, stock_quantity
            FROM products
            WHERE active = 1 AND stock_quantity > 0
            ORDER BY name
        """)
        return [dict(row) for row in rows]


def update_cart(customer_id: str, items: list[dict]) -> dict:
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")

        # 1. Find existing active cart
        cart = db.execute("""
            SELECT cart_id FROM carts
            WHERE customer_id = ? AND status = 'active'
            ORDER BY created_at DESC
            LIMIT 1
        """, (customer_id,)).fetchone()

        # Guest id doubles as cart id (no generated ids)
        cart_id = cart[0] if cart else customer_id

        # 2. Fetch existing quantities
        existing = dict(db.execute("""
            SELECT product_id, quantity
            FROM cart_items
            WHERE cart_id = ?
        """, (cart_id,)))

        updates = {}

        # 3. Calculate quantities and validate inventory
        for item in items:
            pid = item["product_id"]
            current = existing.get(pid, 0)

            if item["action"] == "add":
                quantity = current + item["quantity"]
            elif item["action"] == "set":
                quantity = item["quantity"]
            elif item["action"] == "subtract":
                quantity = current - item["quantity"]
            elif item["action"] == "remove":
                quantity = 0

            if quantity < 0 or quantity > 20:
                return {"error": f"Invalid quantity for {pid}. Current quantity: {current}"}

            price = 0

            if quantity > 0:
                product = db.execute("""
                    SELECT price_paise FROM products
                    WHERE product_id = ?
                    AND active = 1
                    AND stock_quantity >= ?
                """, (pid, quantity)).fetchone()

                if not product:
                    return {"error": f"{pid} is unavailable or has insufficient stock."}

                price = product[0]

            existing[pid] = quantity
            updates[pid] = (quantity, price)

        # 4. Create cart if required
        if not cart:
            if not any(existing.values()):
                return {"error": "Cart is already empty."}

            db.execute("""
                INSERT INTO carts (cart_id, customer_id)
                VALUES (?, ?)
            """, (cart_id, customer_id))

        # 5. Insert, update or delete cart items
        for pid, (quantity, price) in updates.items():

            if quantity == 0:
                db.execute("""
                    DELETE FROM cart_items
                    WHERE cart_id = ? AND product_id = ?
                """, (cart_id, pid))

            else:
                db.execute("""
                    INSERT INTO cart_items
                        (cart_id, product_id, quantity, unit_price_paise)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(cart_id, product_id)
                    DO UPDATE SET
                        quantity = excluded.quantity,
                        unit_price_paise = excluded.unit_price_paise
                """, (cart_id, pid, quantity, price))

        # 6. Fetch updated cart items
        db.row_factory = sqlite3.Row

        rows = db.execute("""
            SELECT ci.product_id, p.name, ci.quantity,
                   ci.unit_price_paise / 100.0 AS unit_price,
                   ci.quantity * ci.unit_price_paise / 100.0 AS subtotal
            FROM cart_items ci
            JOIN products p ON ci.product_id = p.product_id
            WHERE ci.cart_id = ?
        """, (cart_id,)).fetchall()

        cart_items = [dict(row) for row in rows]

        # 7. Fetch total maintained by SQLite triggers
        total_paise = db.execute("""
            SELECT total_paise FROM carts WHERE cart_id = ?
        """, (cart_id,)).fetchone()[0]

        # 8. Prepare tool response
        return {
            "message": "Cart updated successfully",
            "customer_id": customer_id,
            "cart_id": cart_id,
            "items": cart_items,
            "total_quantity": sum(item["quantity"] for item in cart_items),
            "total_rupees": total_paise / 100,
            "currency": "INR"
        }


def get_cart(customer_id: str) -> dict:
    with closing(sqlite3.connect(DB)) as db:
        db.row_factory = sqlite3.Row

        cart = db.execute("""
            SELECT cart_id FROM carts
            WHERE customer_id = ? AND status = 'active'
            LIMIT 1
        """, (customer_id,)).fetchone()

        if not cart:
            return {
                "message": "Your cart is empty",
                "items": [],
                "total": 0
            }

        rows = db.execute("""
            SELECT
                ci.product_id,
                p.name,
                ci.quantity,
                ci.unit_price_paise / 100.0 AS unit_price,
                ci.quantity * ci.unit_price_paise / 100.0 AS subtotal
            FROM cart_items ci
            JOIN products p ON ci.product_id = p.product_id
            WHERE ci.cart_id = ?
        """, (cart["cart_id"],)).fetchall()

        items = [dict(row) for row in rows]

        return {
            "customer_id": customer_id,
            "cart_id": cart["cart_id"],
            "items": items,
            "total_quantity": sum(item["quantity"] for item in items),
            "total": sum(item["subtotal"] for item in items),
            "currency": "INR"
        }
