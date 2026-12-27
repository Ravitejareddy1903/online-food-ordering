"""Menu service (5002): categorised menu from SQLite."""
from flask import Flask, jsonify, request

from common import db, init_db

app = Flask(__name__)
init_db()


@app.get("/health")
def health():
    return jsonify({"service": "menu", "status": "running"})


@app.get("/menu")
def get_menu():
    category = request.args.get("category")
    with db() as conn:
        if category:
            rows = conn.execute(
                "SELECT * FROM menu_items WHERE available=1 AND category=? ORDER BY id",
                (category,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM menu_items WHERE available=1 ORDER BY category, id"
            ).fetchall()
    items = [dict(r) for r in rows]
    for it in items:
        it["veg"] = bool(it["veg"])
    return jsonify(items)


@app.get("/menu/categories")
def categories():
    with db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM menu_items WHERE available=1 ORDER BY category"
        ).fetchall()
    return jsonify([r["category"] for r in rows])


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5002, debug=False)
