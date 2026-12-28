"""End-to-end smoke test against a running gateway.

Usage:  python tests/smoke_test.py [base_url]     (default http://127.0.0.1:8000)
Covers: health, register, login, menu, cart, checkout (success + failure),
order history, notifications, admin advance through every status.
"""
import sys
import time

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
email = f"ravi.test.{int(time.time())}@example.com"


def check(name, cond, extra=""):
    print(("PASS" if cond else "FAIL"), name, extra)
    if not cond:
        sys.exit(1)


r = requests.get(f"{BASE}/api/health", timeout=10)
check("gateway + all 8 services healthy",
      r.status_code == 200 and all(v == "running" for v in r.json()["services"].values()),
      str(r.json()))

r = requests.get(f"{BASE}/", timeout=10)
check("web UI served", r.status_code == 200 and "Ravi" in r.text)

r = requests.post(f"{BASE}/api/auth/register",
                  json={"name": "Ravi Test", "email": email, "password": "secret123"}, timeout=10)
check("register", r.status_code == 201, r.text[:200])
token = r.json()["token"]
H = {"Authorization": f"Bearer {token}"}

r = requests.post(f"{BASE}/api/auth/login",
                  json={"email": email, "password": "wrong-pass"}, timeout=10)
check("wrong password rejected", r.status_code == 401)

r = requests.post(f"{BASE}/api/auth/login",
                  json={"email": email, "password": "secret123"}, timeout=10)
check("login", r.status_code == 200 and r.json()["user"]["email"] == email)

menu = requests.get(f"{BASE}/api/menu", timeout=10).json()
check("menu has 28 items in 10 categories, all with photos",
      len(menu) == 28 and len({i["category"] for i in menu}) == 10
      and all(i.get("image_url") for i in menu),
      f"{len(menu)} items, categories={sorted({i['category'] for i in menu})}")

requests.post(f"{BASE}/api/cart", json={"item_id": 1, "quantity": 2}, headers=H, timeout=10)
requests.post(f"{BASE}/api/cart", json={"item_id": 2, "quantity": 1}, headers=H, timeout=10)
cart = requests.get(f"{BASE}/api/cart", headers=H, timeout=10).json()
check("cart total 2x80+180=340", cart["total"] == 340 and cart["count"] == 3, str(cart))

r = requests.post(f"{BASE}/api/checkout",
                  json={"address": "12 Main Road, Tadipatri", "payment_success": False},
                  headers=H, timeout=10)
check("simulated payment failure -> 402, cart kept", r.status_code == 402, r.text[:200])
cart = requests.get(f"{BASE}/api/cart", headers=H, timeout=10).json()
check("cart kept after payment failure", cart["total"] == 340)

r = requests.post(f"{BASE}/api/checkout",
                  json={"address": "12 Main Road, Tadipatri", "payment_success": True},
                  headers=H, timeout=10)
check("checkout success", r.status_code == 201, r.text[:200])
order_id = r.json()["order"]["order_id"]
check("order placed, payment simulated",
      r.json()["order"]["status"] == "placed" and r.json()["payment"]["simulated"] is True)
cart = requests.get(f"{BASE}/api/cart", headers=H, timeout=10).json()
check("cart cleared after checkout", cart["count"] == 0)

orders = requests.get(f"{BASE}/api/orders", headers=H, timeout=10).json()
check("order history per user", any(o["order_id"] == order_id for o in orders),
      f"{len(orders)} orders")

notes = requests.get(f"{BASE}/api/notifications", headers=H, timeout=10).json()
check("notifications recorded", len(notes) >= 2, f"{len(notes)} notifications")

# Admin / restaurant flow
r = requests.post(f"{BASE}/api/auth/login",
                  json={"email": "admin@ravifood.local", "password": "admin123"}, timeout=10)
check("admin login", r.status_code == 200 and r.json()["user"]["role"] == "admin", r.text[:200])
AH = {"Authorization": f"Bearer {r.json()['token']}"}

r = requests.get(f"{BASE}/api/admin/orders", headers=H, timeout=10)
check("customer blocked from admin view", r.status_code == 403)

expected = ["accepted", "preparing", "ready", "out_for_delivery", "delivered"]
for want in expected:
    r = requests.post(f"{BASE}/api/admin/orders/{order_id}/advance",
                      json={"action": "advance"}, headers=AH, timeout=10)
    check(f"admin advance -> {want}",
          r.status_code == 200 and r.json()["status"] == want, r.text[:200])

order = requests.get(f"{BASE}/api/orders/{order_id}", headers=H, timeout=10).json()
check("customer sees delivered", order["status"] == "delivered" and bool(order.get("driver")))

print("\nALL SMOKE TESTS PASSED")
