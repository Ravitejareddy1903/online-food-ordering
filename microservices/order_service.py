"""Order service (5008): orders, history, status flow."""
import json

from flask import Flask, jsonify, request

from common import ORDER_FLOW, ORDER_LABELS, db, init_db, now

app = Flask(__name__)
init_db()


def order_view(row):
    order = dict(row)
    order["order_id"] = order.pop("id")
    order["items"] = json.loads(order.pop("items_json"))
    order["status_label"] = ORDER_LABELS.get(order["status"], order["status"])
    order["flow"] = ORDER_FLOW
    return order


@app.get("/health")
def health():
    return jsonify({"service": "order", "status": "running"})


@app.post("/orders")
def create_order():
    data = request.get_json(force=True, silent=True) or {}
    if not data.get("user_id") or not data.get("address") or not data.get("items"):
        return jsonify({"error": "user_id, address and items required"}), 400
    ts = now()
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO orders(user_id,customer,address,items_json,total,status,created_at,updated_at)"
            " VALUES(?,?,?,?,?,'placed',?,?)",
            (data["user_id"], data.get("customer", "Guest"), data["address"],
             json.dumps(data["items"]), int(data.get("total", 0)), ts, ts),
        )
        row = conn.execute("SELECT * FROM orders WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify(order_view(row)), 201


@app.get("/orders")
def list_orders():
    user_id = request.args.get("user_id", type=int)
    with db() as conn:
        if user_id:
            rows = conn.execute(
                "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (user_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return jsonify([order_view(r) for r in rows])


@app.get("/orders/<int:order_id>")
def get_order(order_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    return (jsonify(order_view(row)), 200) if row else (jsonify({"error": "Order not found"}), 404)


@app.post("/orders/<int:order_id>/status")
def set_status(order_id):
    data = request.get_json(force=True, silent=True) or {}
    new_status = data.get("status")
    with db() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not row:
            return jsonify({"error": "Order not found"}), 404
        current = row["status"]
        if new_status == "rejected":
            if current not in ("placed", "accepted"):
                return jsonify({"error": f"Cannot reject an order that is {current}"}), 409
        elif new_status in ORDER_FLOW:
            if current not in ORDER_FLOW or ORDER_FLOW.index(new_status) != ORDER_FLOW.index(current) + 1:
                return jsonify({"error": f"Order is '{current}'; move to the next stage only"}), 409
        elif new_status == "payment_failed" and current == "placed":
            pass
        else:
            return jsonify({"error": "Invalid status transition"}), 400
        conn.execute(
            "UPDATE orders SET status=?, driver=COALESCE(?,driver), updated_at=? WHERE id=?",
            (new_status, data.get("driver"), now(), order_id),
        )
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    return jsonify(order_view(row))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5008, debug=False)
