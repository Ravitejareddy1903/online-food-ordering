"""Shared storage: Postgres in production, SQLite locally.

Each microservice owns its own tables logically; they share one database
only because Render's free tier runs this whole project as one web service.
When DATABASE_URL is set (Render Postgres via Blueprint) data persists
across redeploys/restarts. Without it, a local SQLite file is used, so
`python run_all.py` works with zero setup.
Services write plain SQL with `?` placeholders either way; the wrapper
below translates for Postgres (%s placeholders, RETURNING id).
"""
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "data", "app.db"))
DATABASE_URL = os.environ.get("DATABASE_URL", "")
IS_PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))
_lock = threading.Lock()
# Tables whose INSERTs need the new id back (cur.lastrowid in services).
_ID_TABLES = ("users", "orders", "payments", "notifications")

MENU_ITEMS = [
    # id, name, category, price (INR), description, veg, emoji, image_url (Unsplash)
    (1, 'Veg Burger', 'Burgers', 80, 'Crispy veg patty, cheese, house sauce', 1, '🍔',
     'https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=800&q=80&auto=format&fit=crop'),
    (2, 'Paneer Pizza', 'Pizza', 180, 'Paneer tikka, capsicum, mozzarella', 1, '🍕',
     'https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=800&q=80&auto=format&fit=crop'),
    (3, 'French Fries', 'Sides', 70, 'Golden fries with peri-peri sprinkle', 1, '🍟',
     'https://images.unsplash.com/photo-1573080496219-bb080dd4f877?w=800&q=80&auto=format&fit=crop'),
    (4, 'Chicken Burger', 'Burgers', 120, 'Grilled chicken, lettuce, mayo', 0, '🍔',
     'https://images.unsplash.com/photo-1606755962773-d324e0a13086?w=800&q=80&auto=format&fit=crop'),
    (5, 'Margherita Pizza', 'Pizza', 150, 'Tomato, basil, mozzarella', 1, '🍕',
     'https://images.unsplash.com/photo-1574071318508-1cdbab80d002?w=800&q=80&auto=format&fit=crop'),
    (6, 'Chicken Biryani', 'Mains', 220, 'Hyderabadi dum biryani with raita', 0, '🍗',
     'https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=800&q=80&auto=format&fit=crop'),
    (7, 'Veg Biryani', 'Mains', 160, 'Seasonal vegetables, saffron rice', 1, '🍚',
     'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=800&q=80&auto=format&fit=crop'),
    (8, 'Paneer Butter Masala', 'Mains', 190, 'Creamy tomato gravy, paneer cubes', 1, '🍛',
     'https://images.unsplash.com/photo-1631452180519-c014fe946bc7?w=800&q=80&auto=format&fit=crop'),
    (9, 'Butter Naan (2 pc)', 'Breads', 60, 'Tandoor naan brushed with butter', 1, '🫓',
     'https://icytales.com/wp-content/uploads/2023/08/sweetyoga-justine-C93EET79kU-unsplash-scaled.jpg'),
    (10, 'Masala Dosa', 'South Indian', 90, 'Crisp dosa, potato masala, chutney + sambar', 1, '🥞',
     'https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=800&q=80&auto=format&fit=crop'),
    (11, 'Idli Sambar (4 pc)', 'South Indian', 60, 'Soft idlis with sambar and chutney', 1, '🍽️',
     'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=800&q=80&auto=format&fit=crop'),
    (12, 'Hakka Noodles', 'Chinese', 140, 'Wok-tossed noodles, crunchy vegetables', 1, '🍜',
     'https://images.unsplash.com/photo-1585032226651-759b368d7246?w=800&q=80&auto=format&fit=crop'),
    (13, 'Chilli Chicken', 'Chinese', 210, 'Batter-fried chicken, chilli-garlic sauce', 0, '🌶️',
     'https://images.unsplash.com/photo-1569058242253-92a9c755a0ec?w=800&q=80&auto=format&fit=crop'),
    (14, 'Cold Coffee', 'Beverages', 99, 'Blended cold coffee with ice cream scoop', 1, '🧋',
     'https://images.unsplash.com/photo-1461023058943-07fcbe16d735?w=800&q=80&auto=format&fit=crop'),
    (15, 'Sweet Lassi', 'Beverages', 70, 'Thick Punjabi-style sweet lassi', 1, '🥛',
     'https://images.unsplash.com/photo-1572490122747-3968b75cc699?w=800&q=80&auto=format&fit=crop'),
    (16, 'Gulab Jamun (4 pc)', 'Desserts', 80, 'Warm gulab jamun with syrup', 1, '🍮',
     'https://images.unsplash.com/photo-1666190092159-3171cf0fbb12?w=800&q=80&auto=format&fit=crop'),
    (17, 'Cheese Burst Pizza', 'Pizza', 240, 'Loaded mozzarella, oregano, chilli flakes', 1, '🍕',
     'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=800&q=80&auto=format&fit=crop'),
    (18, 'Peri Peri Chicken Wings', 'Starters', 230, 'Spicy peri-peri glaze, mint dip', 0, '🍗',
     'https://images.unsplash.com/photo-1527477396000-e27163b481c2?w=800&q=80&auto=format&fit=crop'),
    (19, 'Paneer Tikka', 'Starters', 200, 'Char-grilled paneer, capsicum, onion', 1, '🧀',
     'https://images.unsplash.com/photo-1567188040759-fb8a883dc6d8?w=800&q=80&auto=format&fit=crop'),
    (20, 'Samosa (2 pc)', 'Starters', 60, 'Crisp pastry, spiced potato-pea filling', 1, '🥟',
     'https://images.unsplash.com/photo-1601050690597-df0568f70950?w=800&q=80&auto=format&fit=crop'),
    (21, 'Butter Chicken', 'Mains', 280, 'Creamy tomato makhani, tandoori chicken', 0, '🍛',
     'https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?w=800&q=80&auto=format&fit=crop'),
    (22, 'Veg Thali', 'Mains', 200, 'Dal, sabzi, roti, rice, papad and sweet', 1, '🍱',
     'https://d3lzcn6mbbadaf.cloudfront.net/media/details/zoshua-colah-3oqXwGDS_aY-unsplash.jpg'),
    (23, 'Grilled Sandwich', 'Sides', 110, 'Triple-layer veg sandwich, mint chutney', 1, '🥪',
     'https://images.unsplash.com/photo-1528735602780-2552fd46c7af?w=800&q=80&auto=format&fit=crop'),
    (24, 'Masala Maggi', 'Chinese', 110, 'Street-style masala noodles, veggies', 1, '🍜',
     'https://images.unsplash.com/photo-1612929633738-8fe44f7ec841?w=800&q=80&auto=format&fit=crop'),
    (25, 'Veg Fried Rice', 'Chinese', 150, 'Smoky wok rice, crunchy vegetables', 1, '🍚',
     'https://images.unsplash.com/photo-1603133872878-684f208fb84b?w=800&q=80&auto=format&fit=crop'),
    (26, 'Chicken Fried Rice', 'Chinese', 190, 'Egg and chicken wok rice, spring onion', 0, '🍚',
     'https://images.unsplash.com/photo-1512058564366-18510be2db19?w=800&q=80&auto=format&fit=crop'),
    (27, 'Fresh Lime Soda', 'Beverages', 60, 'Sweet-salted lime soda, mint', 1, '🍋',
     'https://images.unsplash.com/photo-1556679343-c7306c1976bc?w=800&q=80&auto=format&fit=crop'),
    (28, 'Brownie Sundae', 'Desserts', 140, 'Warm brownie, vanilla ice cream, chocolate sauce', 1, '🍨',
     'https://images.unsplash.com/photo-1551024506-0bccd828d307?w=800&q=80&auto=format&fit=crop'),
]

ORDER_FLOW = ["placed", "accepted", "preparing", "ready", "out_for_delivery", "delivered"]
ORDER_LABELS = {
    "placed": "Placed",
    "accepted": "Restaurant accepted",
    "preparing": "Preparing",
    "ready": "Ready for pickup",
    "out_for_delivery": "Out for delivery",
    "delivered": "Delivered",
    "rejected": "Rejected by restaurant",
    "payment_failed": "Payment failed",
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class _Cursor:
    """Minimal cursor: fetchone/fetchall + lastrowid, both backends."""

    def __init__(self, cur, lastrowid=None):
        self._cur = cur
        self.lastrowid = lastrowid if lastrowid is not None else getattr(cur, "lastrowid", None)

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __iter__(self):
        return iter(self._cur.fetchall())


class _Conn:
    """Connection wrapper so services use one SQL dialect (`?` placeholders).

    Postgres: `?` -> `%s`, INSERTs into id tables get `RETURNING id` so
    `cur.lastrowid` works. SQLite: passed through unchanged.
    Use as `with db() as conn:` — commits on success, rolls back on error,
    always closes.
    """

    def __init__(self, raw):
        self._raw = raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        try:
            if exc_type is None:
                self._raw.commit()
            else:
                self._raw.rollback()
        finally:
            self._raw.close()
        return False

    def execute(self, sql, params=()):
        if not IS_PG:
            return _Cursor(self._raw.execute(sql, params))
        pg_sql = sql.replace("?", "%s")
        cur = self._raw.cursor()
        m = re.match(r"\s*INSERT\s+INTO\s+(\w+)", pg_sql, re.I)
        if m and m.group(1).lower() in _ID_TABLES and "RETURNING" not in pg_sql.upper():
            cur.execute(pg_sql.rstrip().rstrip(";") + " RETURNING id", params)
            row = cur.fetchone()
            return _Cursor(cur, lastrowid=row["id"] if row else None)
        cur.execute(pg_sql, params)
        return _Cursor(cur)

    def executemany(self, sql, seq):
        if not IS_PG:
            return _Cursor(self._raw.executemany(sql, seq))
        cur = self._raw.cursor()
        cur.executemany(sql.replace("?", "%s"), seq)
        return _Cursor(cur)

    def executescript(self, script):
        if not IS_PG:
            return _Cursor(self._raw.executescript(script))
        cur = self._raw.cursor()
        for stmt in script.split(";"):
            if stmt.strip():
                cur.execute(stmt)
        return _Cursor(cur)


def db():
    if IS_PG:
        import psycopg
        from psycopg.rows import dict_row

        return _Conn(psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10))
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return _Conn(conn)


def init_db():
    # SERIAL on Postgres, AUTOINCREMENT on SQLite; rest of DDL is shared.
    auto_id = "SERIAL PRIMARY KEY" if IS_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with _lock, db() as conn:
        if IS_PG:
            # All 8 services call init_db() at startup; serialize them so
            # concurrent CREATE TABLE / upserts cannot race on Postgres.
            conn.execute("SELECT pg_advisory_xact_lock(727272)")
        conn.executescript(
            f"""
            CREATE TABLE IF NOT EXISTS users(
                id {auto_id},
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'customer',
                created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tokens(
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS menu_items(
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
                price INTEGER NOT NULL, description TEXT, veg INTEGER NOT NULL DEFAULT 1,
                emoji TEXT, image_url TEXT, available INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS cart_items(
                user_id INTEGER NOT NULL, item_id INTEGER NOT NULL, quantity INTEGER NOT NULL,
                PRIMARY KEY(user_id, item_id));
            CREATE TABLE IF NOT EXISTS orders(
                id {auto_id},
                user_id INTEGER NOT NULL, customer TEXT NOT NULL, address TEXT NOT NULL,
                items_json TEXT NOT NULL, total INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'placed',
                driver TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS payments(
                id {auto_id},
                order_id INTEGER NOT NULL, amount INTEGER NOT NULL,
                status TEXT NOT NULL, simulated INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS notifications(
                id {auto_id},
                user_id INTEGER, customer TEXT, message TEXT NOT NULL, created_at TEXT NOT NULL);
            """
        )
        # Migrate DBs created before image_url existed (e.g. old local DB).
        if IS_PG:
            cols = {r["column_name"] for r in conn.execute(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_name='menu_items'")}
        else:
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(menu_items)")}
        if "image_url" not in cols:
            conn.execute("ALTER TABLE menu_items ADD COLUMN image_url TEXT")
        # Upsert (not INSERT OR IGNORE) so new items/photos/prices reach an
        # existing database on redeploy instead of keeping stale rows.
        # ON CONFLICT ... excluded.* works the same on SQLite and Postgres.
        conn.executemany(
            "INSERT INTO menu_items(id,name,category,price,description,veg,emoji,image_url)"
            " VALUES(?,?,?,?,?,?,?,?)"
            " ON CONFLICT(id) DO UPDATE SET name=excluded.name, category=excluded.category,"
            " price=excluded.price, description=excluded.description, veg=excluded.veg,"
            " emoji=excluded.emoji, image_url=excluded.image_url, available=1",
            MENU_ITEMS,
        )
        # Seed a restaurant/admin account for the demo (change via env vars).
        from werkzeug.security import generate_password_hash

        admin_email = os.environ.get("ADMIN_EMAIL", "admin@ravifood.local")
        admin_hash = os.environ.get("ADMIN_PASSWORD_HASH")
        if not admin_hash:
            admin_hash = generate_password_hash(os.environ.get("ADMIN_PASSWORD", "admin123"))
        conn.execute(
            "INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)"
            " ON CONFLICT(email) DO UPDATE SET password_hash=excluded.password_hash, role='admin'",
            ("Restaurant Admin", admin_email, admin_hash, "admin", now()),
        )


def rows_to_dicts(rows):
    return [dict(r) for r in rows]
