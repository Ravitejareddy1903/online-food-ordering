"""API gateway (public, $PORT): serves the web UI and routes /api/* to services.

Only this process is exposed on Render; the 8 microservices listen on
127.0.0.1:5001-5008 inside the same container.
"""
import os

import requests
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__)
USER = "http://127.0.0.1:5001"
MENU = "http://127.0.0.1:5002"
CART = "http://127.0.0.1:5003"
PAYMENT = "http://127.0.0.1:5004"
RESTAURANT = "http://127.0.0.1:5005"
DELIVERY = "http://127.0.0.1:5006"
NOTIFY = "http://127.0.0.1:5007"
ORDERS = "http://127.0.0.1:5008"
TEMPLATES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")


def proxy(method, url, **kwargs):
    try:
        r = requests.request(method, url, timeout=5, **kwargs)
    except requests.RequestException:
        return jsonify({"error": "A service is starting up — try again in a few seconds"}), 503
    try:
        return jsonify(r.json()), r.status_code
    except ValueError:
        return jsonify({"error": "Unexpected service response"}), 502


def current_user():
    """Return (user, error_response). Validates the Bearer token via user service."""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None, (jsonify({"error": "Login required"}), 401)
    try:
        r = requests.get(f"{USER}/auth/me", headers={"Authorization": auth}, timeout=5)
    except requests.RequestException:
        return None, (jsonify({"error": "User service unavailable"}), 503)
    if r.status_code != 200:
        return None, (jsonify(r.json()), r.status_code)
    return r.json()["user"], None


def notify(user, message):
    try:
        requests.post(
            f"{NOTIFY}/notify",
            json={"user_id": user["id"], "customer": user["name"], "message": message},
            timeout=3,
        )
    except requests.RequestException:
        pass


# ---------------------------------------------------------------- UI / health
@app.get("/")
def home():
    return send_from_directory(TEMPLATES, "index.html")


@app.get("/health")
def health():
    return jsonify({"service": "api-gateway", "status": "running"})


@app.get("/api/health")
def api_health():
    services = {}
    for name, base in [
        ("user", USER), ("menu", MENU), ("cart", CART), ("payment", PAYMENT),
        ("restaurant", RESTAURANT), ("delivery", DELIVERY),
        ("notification", NOTIFY), ("order", ORDERS),
    ]:
        try:
            services[name] = requests.get(f"{base}/health", timeout=2).json().get("status")
        except requests.RequestException:
            services[name] = "down"
    return jsonify({"gateway": "running", "services": services})


# ---------------------------------------------------------------- auth
@app.post("/api/auth/register")
def register():
    return proxy("POST", f"{USER}/auth/register", json=request.get_json(force=True, silent=True) or {})


@app.post("/api/auth/login")
def login():
    return proxy("POST", f"{USER}/auth/login", json=request.get_json(force=True, silent=True) or {})


@app.get("/api/auth/me")
def me():
    user, err = current_user()
    return err if err else jsonify({"user": user})


@app.post("/api/auth/logout")
def logout():
    return proxy("POST", f"{USER}/auth/logout",
                 headers={"Authorization": request.headers.get("Authorization", "")})


# ---------------------------------------------------------------- menu / cart
@app.get("/api/menu")
def menu():
    return proxy("GET", f"{MENU}/menu", params=request.args)


@app.get("/api/menu/categories")
def categories():
    return proxy("GET", f"{MENU}/menu/categories")


@app.get("/api/cart")
def get_cart():
    user, err = current_user()
    return err if err else proxy("GET", f"{CART}/cart", params={"user_id": user["id"]})


@app.post("/api/cart")
def add_cart():
    user, err = current_user()
    if err:
        return err
    data = request.get_json(force=True, silent=True) or {}
    data["user_id"] = user["id"]
    return proxy("POST", f"{CART}/cart", json=data)


@app.post("/api/cart/set")
def set_cart():
    user, err = current_user()
    if err:
        return err
    data = request.get_json(force=True, silent=True) or {}
    data["user_id"] = user["id"]
    return proxy("POST", f"{CART}/cart/set", json=data)


# ---------------------------------------------------------------- checkout / orders
@app.post("/api/checkout")
def checkout():
    user, err = current_user()
    if err:
        return err
    data = request.get_json(force=True, silent=True) or {}
    address = (data.get("address") or "").strip()
    if not address:
        return jsonify({"error": "Delivery address is required"}), 400
    cart = requests.get(f"{CART}/cart", params={"user_id": user["id"]}, timeout=5).json()
    if not cart.get("items"):
        return jsonify({"error": "Cart is empty"}), 400

    items = [
        {"item_id": i["item_id"], "name": i["name"], "price": i["price"],
         "quantity": i["quantity"], "subtotal": i["subtotal"]}
        for i in cart["items"]
    ]
    created = requests.post(f"{ORDERS}/orders", json={
        "user_id": user["id"], "customer": user["name"], "address": address,
        "items": items, "total": cart["total"],
    }, timeout=5)
    if created.status_code != 201:
        return jsonify(created.json()), created.status_code
    order = created.json()

    payment = requests.post(f"{PAYMENT}/payments", json={
        "order_id": order["order_id"], "amount": cart["total"],
        "success": bool(data.get("payment_success", True)),
    }, timeout=5)
    if payment.status_code != 201:
        requests.post(f"{ORDERS}/orders/{order['order_id']}/status",
                      json={"status": "payment_failed"}, timeout=5)
        order["status"] = "payment_failed"
        order["status_label"] = "Payment failed"
        notify(user, f"Payment failed for order #{order['order_id']} (simulated). Cart kept — please retry.")
        return jsonify({"order": order, "payment": payment.json()}), 402

    requests.delete(f"{CART}/cart", params={"user_id": user["id"]}, timeout=5)
    notify(user, f"Order #{order['order_id']} placed — ₹{cart['total']} (simulated payment success).")
    return jsonify({"order": order, "payment": payment.json()}), 201


@app.get("/api/orders")
def my_orders():
    user, err = current_user()
    return err if err else proxy("GET", f"{ORDERS}/orders", params={"user_id": user["id"]})


@app.get("/api/orders/<int:order_id>")
def get_order(order_id):
    user, err = current_user()
    if err:
        return err
    r = requests.get(f"{ORDERS}/orders/{order_id}", timeout=5)
    if r.status_code == 200 and user["role"] != "admin" and r.json()["user_id"] != user["id"]:
        return jsonify({"error": "Order not found"}), 404
    return jsonify(r.json()), r.status_code


@app.get("/api/notifications")
def notifications():
    user, err = current_user()
    return err if err else proxy("GET", f"{NOTIFY}/notifications", params={"user_id": user["id"]})


# ---------------------------------------------------------------- restaurant / admin
def require_admin():
    user, err = current_user()
    if err:
        return None, err
    if user["role"] != "admin":
        return None, (jsonify({"error": "Restaurant/admin login required"}), 403)
    return user, None


@app.get("/api/admin/orders")
def admin_orders():
    _, err = require_admin()
    return err if err else proxy("GET", f"{ORDERS}/orders")


@app.post("/api/admin/orders/<int:order_id>/advance")
def admin_advance(order_id):
    """One button per stage: placed→accepted→preparing→ready→out_for_delivery→delivered."""
    _, err = require_admin()
    if err:
        return err
    data = request.get_json(force=True, silent=True) or {}
    action = data.get("action", "advance")
    current = requests.get(f"{ORDERS}/orders/{order_id}", timeout=5)
    if current.status_code != 200:
        return jsonify(current.json()), current.status_code
    order = current.json()
    routes = {
        "placed": ("POST", f"{RESTAURANT}/restaurant/decision", {"order_id": order_id, "accept": True}),
        "accepted": ("POST", f"{RESTAURANT}/restaurant/preparing", {"order_id": order_id}),
        "preparing": ("POST", f"{RESTAURANT}/restaurant/ready", {"order_id": order_id}),
        "ready": ("POST", f"{DELIVERY}/delivery",
                  {"order_id": order_id, "driver": data.get("driver", "Driver 1")}),
        "out_for_delivery": ("POST", f"{DELIVERY}/delivery/{order_id}/delivered", None),
    }
    if action == "reject":
        r = requests.post(f"{RESTAURANT}/restaurant/decision",
                          json={"order_id": order_id, "accept": False}, timeout=5)
    elif order["status"] in routes:
        method, url, payload = routes[order["status"]]
        r = requests.request(method, url, json=payload, timeout=5)
    else:
        return jsonify({"error": f"Order is '{order['status']}' — nothing to advance"}), 409
    if r.status_code == 200:
        updated = r.json()
        notify({"id": order["user_id"], "name": order["customer"]},
               f"Order #{order_id}: {updated.get('status_label', updated.get('status'))}.")
    return jsonify(r.json()), r.status_code


# Legacy aliases from the original project (menu only; the rest now need login).
@app.get("/menu")
def legacy_menu():
    return proxy("GET", f"{MENU}/menu")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), debug=False)
