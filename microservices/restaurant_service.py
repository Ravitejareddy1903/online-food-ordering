"""Restaurant service (5005): accept/reject, preparing, ready.
Delegates status changes to the order service (single source of truth)."""
import requests
from flask import Flask, jsonify, request

ORDERS = "http://127.0.0.1:5008"
app = Flask(__name__)


def advance(order_id, status):
    r = requests.post(f"{ORDERS}/orders/{order_id}/status", json={"status": status}, timeout=3)
    return jsonify(r.json()), r.status_code


@app.get("/health")
def health():
    return jsonify({"service": "restaurant", "status": "running"})


@app.post("/restaurant/decision")
def decision():
    data = request.get_json(force=True, silent=True) or {}
    return advance(data.get("order_id"), "accepted" if data.get("accept", True) else "rejected")


@app.post("/restaurant/preparing")
def preparing():
    data = request.get_json(force=True, silent=True) or {}
    return advance(data.get("order_id"), "preparing")


@app.post("/restaurant/ready")
def ready():
    data = request.get_json(force=True, silent=True) or {}
    return advance(data.get("order_id"), "ready")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5005, debug=False)
