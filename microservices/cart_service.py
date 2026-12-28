"""Cart service (5003): per-user persistent cart."""
from flask import Flask, jsonify, request

from common import db, init_db

app = Flask(__name__)
init_db()


def cart_view(conn, user_id):
    rows = conn.execute(
        "SELECT c.item_id, c.quantity, m.name, m.price, m.emoji, m.category"
        " FROM cart_items c JOIN menu_items m ON m.id=c.item_id"
        " WHERE c.user_id=? ORDER BY c.item_id",
        (user_id,),
    ).fetchall()
    items, total = [], 0
    for r in rows:
        subtotal = r["price"] * r["quantity"]
        total += subtotal
        items.append({**dict(r), "subtotal": subtotal})
    return {"items": items, "total": total, "count": sum(i["quantity"] for i in items)}


@app.get("/health")
def health():
    return jsonify({"service": "cart", "status": "running"})


@app.get("/cart")
def get_cart():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return jsonify({"error": "user_id required"}), 400
    with db() as conn:
        return jsonify(cart_view(conn, user_id))


@app.post("/cart")
def add_item():
    data = request.get_json(force=True, silent=True) or {}
    user_id, item_id = data.get("user_id"), data.get("item_id")
    quantity = int(data.get("quantity", 1))
    if not user_id or not item_id or quantity < 1:
        return jsonify({"error": "user_id, item_id and positive quantity required"}), 400
    with db() as conn:
        if not conn.execute("SELECT 1 FROM menu_items WHERE id=? AND available=1", (item_id,)).fetchone():
            return jsonify({"error": "Menu item not found"}), 404
        conn.execute(
            "INSERT INTO cart_items(user_id,item_id,quantity) VALUES(?,?,?)"
            " ON CONFLICT(user_id,item_id) DO UPDATE SET quantity=cart_items.quantity+excluded.quantity",
            (user_id, item_id, quantity),
        )
        return jsonify({"message": "Added to cart", "cart": cart_view(conn, user_id)})


@app.post("/cart/set")
def set_item():
    data = request.get_json(force=True, silent=True) or {}
    user_id, item_id = data.get("user_id"), data.get("item_id")
    quantity = int(data.get("quantity", 0))
    if not user_id or not item_id or quantity < 0:
        return jsonify({"error": "Invalid cart update"}), 400
    with db() as conn:
        if quantity == 0:
            conn.execute("DELETE FROM cart_items WHERE user_id=? AND item_id=?", (user_id, item_id))
        else:
            conn.execute(
                "INSERT INTO cart_items(user_id,item_id,quantity) VALUES(?,?,?)"
                " ON CONFLICT(user_id,item_id) DO UPDATE SET quantity=excluded.quantity",
                (user_id, item_id, quantity),
            )
        return jsonify({"cart": cart_view(conn, user_id)})


@app.delete("/cart")
def clear_cart():
    user_id = request.args.get("user_id", type=int)
    if not user_id:
        return jsonify({"error": "user_id required"}), 400
    with db() as conn:
        conn.execute("DELETE FROM cart_items WHERE user_id=?", (user_id,))
    return jsonify({"message": "Cart cleared"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5003, debug=False)
