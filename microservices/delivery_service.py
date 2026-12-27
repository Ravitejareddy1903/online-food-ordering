"""Delivery service (5006): assign driver (out for delivery), mark delivered."""
import requests
from flask import Flask, jsonify, request

ORDERS = "http://127.0.0.1:5008"
app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify({"service": "delivery", "status": "running"})


@app.post("/delivery")
def assign_driver():
    data = request.get_json(force=True, silent=True) or {}
    r = requests.post(
        f"{ORDERS}/orders/{data.get('order_id')}/status",
        json={"status": "out_for_delivery", "driver": data.get("driver", "Driver 1")},
        timeout=3,
    )
    return jsonify(r.json()), r.status_code


@app.post("/delivery/<int:order_id>/delivered")
def delivered(order_id):
    r = requests.post(
        f"{ORDERS}/orders/{order_id}/status", json={"status": "delivered"}, timeout=3
    )
    return jsonify(r.json()), r.status_code


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5006, debug=False)
