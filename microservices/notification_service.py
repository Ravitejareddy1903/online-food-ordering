"""Notification service (5007): per-user notification list (recorded, not SMS/email)."""
from flask import Flask, jsonify, request

from common import db, init_db, now

app = Flask(__name__)
init_db()


@app.get("/health")
def health():
    return jsonify({"service": "notification", "status": "running"})


@app.post("/notify")
def notify():
    data = request.get_json(force=True, silent=True) or {}
    message = data.get("message", "Your order status has changed.")
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO notifications(user_id,customer,message,created_at) VALUES(?,?,?,?)",
            (data.get("user_id"), data.get("customer", "Customer"), message, now()),
        )
        row = conn.execute("SELECT * FROM notifications WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify({"message": "Notification recorded", "notification": dict(row)})


@app.get("/notifications")
def all_notifications():
    user_id = request.args.get("user_id", type=int)
    with db() as conn:
        if user_id:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 50", (user_id,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM notifications ORDER BY id DESC LIMIT 50"
            ).fetchall()
    return jsonify([dict(r) for r in rows])


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5007, debug=False)
