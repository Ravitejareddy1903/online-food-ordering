"""Payment service (5004): SIMULATED payments only — no real money, no cards."""
from flask import Flask, jsonify, request

from common import db, init_db, now

app = Flask(__name__)
init_db()


@app.get("/health")
def health():
    return jsonify({"service": "payment", "status": "running", "mode": "simulated"})


@app.post("/payments")
def pay():
    data = request.get_json(force=True, silent=True) or {}
    success = bool(data.get("success", True))  # simulation switch, clearly labelled in UI
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO payments(order_id,amount,status,simulated,created_at) VALUES(?,?,?,1,?)",
            (data.get("order_id"), int(data.get("amount", 0)),
             "success" if success else "failed", now()),
        )
        payment_id = cur.lastrowid
    body = {
        "payment_id": payment_id,
        "order_id": data.get("order_id"),
        "amount": int(data.get("amount", 0)),
        "status": "success" if success else "failed",
        "simulated": True,
        "note": "Simulated payment — no real money was charged.",
    }
    return jsonify(body), (201 if success else 402)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5004, debug=False)
