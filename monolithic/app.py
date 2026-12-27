import os
from flask import Flask, request, jsonify

app = Flask(__name__)

# In-memory sample data (replace with MySQL/SQLite in a real project)
menu = {
    1: {"name": "Veg Burger", "price": 80, "available": True},
    2: {"name": "Paneer Pizza", "price": 180, "available": True},
    3: {"name": "French Fries", "price": 70, "available": True},
}
cart = {}
orders = {}
next_order_id = 1


@app.get("/")
def home():
    return jsonify({"message": "Online Food Ordering API", "routes": ["/menu", "/cart", "/checkout", "/orders/<id>"]})


# COMPONENT 1: Menu Management
@app.get("/menu")
def browse_menu():
    return jsonify(list(menu.values()))


# COMPONENT 2: Cart Management
@app.post("/cart")
def add_to_cart():
    data = request.get_json(force=True)
    item_id = int(data.get("item_id", 0))
    quantity = int(data.get("quantity", 1))
    if item_id not in menu or quantity < 1:
        return jsonify({"error": "Invalid item or quantity"}), 400
    cart[item_id] = cart.get(item_id, 0) + quantity
    return jsonify({"message": "Item added", "cart": cart})


@app.get("/cart")
def review_cart():
    items, total = [], 0
    for item_id, quantity in cart.items():
        item = menu[item_id]
        subtotal = item["price"] * quantity
        items.append({"name": item["name"], "quantity": quantity,
                      "subtotal": subtotal})
        total += subtotal
    return jsonify({"items": items, "total": total})


# COMPONENT 3: Checkout and Delivery Details
@app.post("/checkout")
def checkout():
    global next_order_id
    data = request.get_json(force=True)
    customer = data.get("customer", "Guest")
    address = data.get("address", "").strip()
    if not cart:
        return jsonify({"error": "Cart is empty"}), 400
    if not address:
        return jsonify({"error": "Delivery address is required"}), 400

    total = sum(menu[i]["price"] * q for i, q in cart.items())

    # COMPONENT 4: Payment Management (simulated)
    payment_success = bool(data.get("payment_success", True))
    if not payment_success:
        return jsonify({"status": "payment_failed",
                        "message": "Payment failed. Please retry."}), 402

    # COMPONENT 5: Order Management
    order_id = next_order_id
    next_order_id += 1
    orders[order_id] = {
        "order_id": order_id,
        "customer": customer,
        "address": address,
        "items": [{"item": menu[i]["name"], "quantity": q}
                  for i, q in cart.items()],
        "total": total,
        "status": "confirmed",
        "restaurant_accepted": None,
        "delivery_status": "not_assigned"
    }
    cart.clear()
    return jsonify({"message": "Order confirmed",
                    "order": orders[order_id]}), 201


# COMPONENT 6: Restaurant Management
@app.post("/restaurant/<int:order_id>/decision")
def restaurant_decision(order_id):
    order = orders.get(order_id)
    if not order:
        return jsonify({"error": "Order not found"}), 404
    accept = bool(request.get_json(force=True).get("accept", False))
    if accept:
        order["restaurant_accepted"] = True
        order["status"] = "preparing"
        return jsonify({"message": "Restaurant accepted order",
                        "order": order})
    order["restaurant_accepted"] = False
    order["status"] = "rejected_refund_initiated"

    # COMPONENT 7: Notification and Refund Management
    return jsonify({"message": "Customer notified; simulated refund initiated",
                    "order": order})


# COMPONENT 8: Food Preparation
@app.post("/restaurant/<int:order_id>/ready")
def food_ready(order_id):
    order = orders.get(order_id)
    if not order:
        return jsonify({"error": "Order not found"}), 404
    if order["restaurant_accepted"] is not True:
        return jsonify({"error": "Restaurant has not accepted this order"}), 409
    order["status"] = "ready_for_pickup"
    return jsonify({"message": "Food is ready for pickup", "order": order})


# COMPONENT 9: Delivery Management
@app.post("/delivery/<int:order_id>/pickup")
def pickup_order(order_id):
    order = orders.get(order_id)
    if not order:
        return jsonify({"error": "Order not found"}), 404
    if order["status"] != "ready_for_pickup":
        return jsonify({"error": "Order is not ready"}), 409
    order["delivery_status"] = "picked_up"
    order["status"] = "out_for_delivery"
    return jsonify({"message": "Driver picked up order", "order": order})


@app.post("/delivery/<int:order_id>/delivered")
def deliver_order(order_id):
    order = orders.get(order_id)
    if not order:
        return jsonify({"error": "Order not found"}), 404
    order["delivery_status"] = "delivered"
    order["status"] = "delivered"
    return jsonify({"message": "Customer received food", "order": order})


# COMPONENT 10: Order Tracking
@app.get("/orders/<int:order_id>")
def track_order(order_id):
    order = orders.get(order_id)
    if not order:
        return jsonify({"error": "Order not found"}), 404
    return jsonify(order)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
