"""Shared SQLite storage for the single-container demo deployment.

Each microservice owns its own tables logically. They share one SQLite file
only because Render's free tier runs this whole project as one web service;
in a real multi-host deployment each service would have its own database.
Note: on Render free tier the filesystem is ephemeral, so data resets on
redeploy/restart. That is fine for a college demo.
"""
import os
import sqlite3
import threading
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "data", "app.db"))
_lock = threading.Lock()

MENU_ITEMS = [
    # id, name, category, price (INR), description, veg, emoji
    (1, "Veg Burger", "Burgers", 80, "Crispy veg patty, cheese, house sauce", 1, "🍔"),
    (2, "Paneer Pizza", "Pizza", 180, "Paneer tikka, capsicum, mozzarella", 1, "🍕"),
    (3, "French Fries", "Sides", 70, "Golden fries with peri-peri sprinkle", 1, "🍟"),
    (4, "Chicken Burger", "Burgers", 120, "Grilled chicken, lettuce, mayo", 0, "🍔"),
    (5, "Margherita Pizza", "Pizza", 150, "Tomato, basil, mozzarella", 1, "🍕"),
    (6, "Chicken Biryani", "Mains", 220, "Hyderabadi dum biryani with raita", 0, "🍗"),
    (7, "Veg Biryani", "Mains", 160, "Seasonal vegetables, saffron rice", 1, "🍚"),
    (8, "Paneer Butter Masala", "Mains", 190, "Creamy tomato gravy, paneer cubes", 1, "🍛"),
    (9, "Butter Naan (2 pc)", "Breads", 60, "Tandoor naan brushed with butter", 1, "🫓"),
    (10, "Masala Dosa", "South Indian", 90, "Crisp dosa, potato masala, chutney + sambar", 1, "🥞"),
    (11, "Idli Sambar (4 pc)", "South Indian", 60, "Soft idlis with sambar and chutney", 1, "🍽️"),
    (12, "Hakka Noodles", "Chinese", 140, "Wok-tossed noodles, crunchy vegetables", 1, "🍜"),
    (13, "Chilli Chicken", "Chinese", 210, "Batter-fried chicken, chilli-garlic sauce", 0, "🌶️"),
    (14, "Cold Coffee", "Beverages", 99, "Blended cold coffee with ice cream scoop", 1, "🧋"),
    (15, "Sweet Lassi", "Beverages", 70, "Thick Punjabi-style sweet lassi", 1, "🥛"),
    (16, "Gulab Jamun (4 pc)", "Desserts", 80, "Warm gulab jamun with syrup", 1, "🍮"),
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


def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    with _lock, db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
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
                emoji TEXT, available INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS cart_items(
                user_id INTEGER NOT NULL, item_id INTEGER NOT NULL, quantity INTEGER NOT NULL,
                PRIMARY KEY(user_id, item_id));
            CREATE TABLE IF NOT EXISTS orders(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL, customer TEXT NOT NULL, address TEXT NOT NULL,
                items_json TEXT NOT NULL, total INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'placed',
                driver TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS payments(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL, amount INTEGER NOT NULL,
                status TEXT NOT NULL, simulated INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS notifications(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER, customer TEXT, message TEXT NOT NULL, created_at TEXT NOT NULL);
            """
        )
        conn.executemany(
            "INSERT OR IGNORE INTO menu_items(id,name,category,price,description,veg,emoji)"
            " VALUES(?,?,?,?,?,?,?)",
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
