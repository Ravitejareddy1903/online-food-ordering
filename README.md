# Online Food Ordering System — by Ravi

Full-stack-feeling college project: **8 Flask microservices + API gateway**,
a mobile-friendly web UI, user accounts, persistent SQLite storage, cart,
checkout, a live order-tracking page, a restaurant/admin view, and notifications.

> 💳 **Payments are SIMULATED** (success/failure switch in the UI).
> No real money is charged — never enter card or bank details.

Built by **CHITTEM REDDY RAVI TEJA REDDY (URK24CS6015)**.

## Live demo

**Try it:** https://online-food-ordering-eyie.onrender.com

Free hosting sleeps when idle — first open can take ~1 minute to wake up.

![Scan to open Ravi's Kitchen](assets/share-qr.svg)

## Architecture

```
Browser ──► API Gateway (public, $PORT) ──► User service        127.0.0.1:5001
                                        ├─► Menu service        127.0.0.1:5002
                                        ├─► Cart service        127.0.0.1:5003
                                        ├─► Payment service     127.0.0.1:5004  (simulated)
                                        ├─► Restaurant service  127.0.0.1:5005
                                        ├─► Delivery service    127.0.0.1:5006
                                        ├─► Notification svc    127.0.0.1:5007
                                        └─► Order service       127.0.0.1:5008
```

- `microservices/` — the full project above. Each service owns its tables
  logically; they share one SQLite file (`data/app.db`) only because Render's
  free tier runs everything as **one** web service. In a real multi-host
  deployment each service would have its own database.
- `monolithic/` — the original single-file version, kept for comparison
  (monolithic vs microservices is a good viva talking point).

**Features:** register/login (hashed passwords + bearer token), 28-item menu
across 10 categories (veg/non-veg) with food photos (Unsplash, emoji
fallback if a photo fails to load), per-user persistent cart, checkout with
delivery address, simulated payment success/failure, per-user order history,
a dedicated Track Order page auto-refreshing live status every 5 seconds
(stepper, driver, address, items, total, last-updated; checkout lands
straight on it), status flow `placed → accepted → preparing → ready → out for delivery →
delivered` (plus rejected / payment_failed), restaurant/admin view to
accept and advance orders, per-user notifications list.

**Restaurant/admin login:** set via `ADMIN_EMAIL` / `ADMIN_PASSWORD_HASH` env vars (see `render.yaml`).

## Run locally

```bash
pip install -r requirements.txt
python run_all.py
```

Open <http://127.0.0.1:8000>. `run_all.py` starts all 8 services, waits for
their `/health` checks, then starts the gateway on `0.0.0.0:$PORT`
(default 8000).

Run the end-to-end smoke test against it:

```bash
python tests/smoke_test.py http://127.0.0.1:8000
```

## Deploy publicly on Render (free)

You need a free Render account (sign up with GitHub or email at
<https://render.com>). Then either:

### Option A — Blueprint (uses `render.yaml`, easiest)
1. Push this folder to a GitHub repo.
2. Render Dashboard → **New +** → **Blueprint** → connect the repo.
3. Render reads `render.yaml`: free Python web service,
   build `pip install -r requirements.txt`, start `python run_all.py`,
   health check `/health`.
4. When asked, set `ADMIN_PASSWORD` to something only you know.
5. **Apply** → wait for the build → open your `https://<name>.onrender.com` URL.

### Option B — Manual web service (no GitHub: use the zip via a repo, or Docker)
1. Render Dashboard → **New +** → **Web Service** → connect the repo.
2. Runtime: **Python 3**, Plan: **Free**.
3. Build command: `pip install -r requirements.txt`
4. Start command: `python run_all.py`
5. Environment: add `ADMIN_PASSWORD` (and optionally `ADMIN_EMAIL`).
   **Do not set `PORT`** — Render injects it and the gateway binds `0.0.0.0:$PORT`.
6. **Create Web Service** → open the generated URL when the deploy is live.

### Free-tier notes (important for the demo)
- The service **sleeps after ~15 min idle**; the first visit then takes
  ~30–60 s to wake. Open the link once before your presentation.
- The filesystem is **ephemeral**: SQLite data (users/orders) **resets on
  redeploy/restart**. Fine for a demo; for permanent data use a hosted
  Postgres (e.g. Render/Neon free tier) — that is the natural next upgrade.
- Only the gateway port is public; the 8 internal services stay on
  `127.0.0.1:5001–5008` inside the same container.

## API (through the gateway)

| Method | Route | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | – | Create account |
| POST | `/api/auth/login` | – | Login, returns token |
| GET | `/api/menu` (`?category=Pizza`) | – | Menu |
| GET/POST | `/api/cart`, POST `/api/cart/set` | customer | Cart |
| POST | `/api/checkout` | customer | Place order (`address`, `payment_success`) |
| GET | `/api/orders`, `/api/orders/<id>` | customer | Order history / tracking |
| GET | `/api/notifications` | customer | Notifications |
| GET | `/api/admin/orders` | admin | All orders |
| POST | `/api/admin/orders/<id>/advance` | admin | Next status stage (or `{"action":"reject"}`) |
| GET | `/api/health` | – | Gateway + all services status |

## Notes

- Passwords are hashed (Werkzeug), tokens are stored hashed, admin routes
  check the `admin` role, and customers can only see their own orders/cart.
- Production upgrades: hosted Postgres, HTTPS-only cookies/JWT expiry,
  a real payment provider (Razorpay/Stripe), logging, and rate limiting.
