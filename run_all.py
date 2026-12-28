"""Start all microservices + API gateway in one process group.

Used for single-container deployment (Render free tier / Docker): internal
services listen on 127.0.0.1:5001-5008, only the gateway is exposed,
on 0.0.0.0:$PORT (default 8000).
"""
import os
import signal
import subprocess
import sys
import time
import urllib.request

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "microservices")
SERVICES = [
    ("user_service.py", 5001),
    ("menu_service.py", 5002),
    ("cart_service.py", 5003),
    ("payment_service.py", 5004),
    ("restaurant_service.py", 5005),
    ("delivery_service.py", 5006),
    ("notification_service.py", 5007),
    ("order_service.py", 5008),
]

procs = []


def shutdown(*_):
    for p in procs:
        if p.poll() is None:
            p.terminate()
    sys.exit(0)


signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)

for svc, _port in SERVICES:
    procs.append(subprocess.Popen([sys.executable, os.path.join(BASE, svc)]))
    print(f"started {svc}", flush=True)

# Wait until every internal service answers /health (max ~30s).
deadline = time.time() + 120
for svc, port in SERVICES:
    while True:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as r:
                if r.status == 200:
                    break
        except Exception:
            if time.time() > deadline:
                print(f"{svc} did not become healthy in time", flush=True)
                shutdown()
            time.sleep(0.3)
    print(f"{svc} healthy on {port}", flush=True)

gateway = subprocess.Popen([sys.executable, os.path.join(BASE, "api_gateway.py")])
procs.append(gateway)
print(f"started api_gateway.py on 0.0.0.0:{os.environ.get('PORT', '8000')}", flush=True)

try:
    while True:
        for p in procs:
            if p.poll() is not None:
                print(f"process exited with code {p.returncode}, shutting down", flush=True)
                shutdown()
        time.sleep(1)
except KeyboardInterrupt:
    shutdown()
