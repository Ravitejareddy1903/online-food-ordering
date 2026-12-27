"""User service (5001): register / login / token auth. Passwords are hashed."""
import hashlib
import re
import secrets

from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from common import db, init_db, now

app = Flask(__name__)
init_db()
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def public(user):
    return {"id": user["id"], "name": user["name"], "email": user["email"], "role": user["role"]}


def issue_token(user_id):
    token = secrets.token_urlsafe(32)
    with db() as conn:
        conn.execute(
            "INSERT INTO tokens(token_hash,user_id,created_at) VALUES(?,?,?)",
            (hashlib.sha256(token.encode()).hexdigest(), user_id, now()),
        )
    return token


@app.get("/health")
def health():
    return jsonify({"service": "user", "status": "running"})


@app.post("/auth/register")
def register():
    data = request.get_json(force=True, silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not name or not EMAIL_RE.match(email):
        return jsonify({"error": "Enter a name and a valid email"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    with db() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            return jsonify({"error": "Email already registered — please log in"}), 409
        cur = conn.execute(
            "INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
            (name, email, generate_password_hash(password), "customer", now()),
        )
        user = conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify({"user": public(user), "token": issue_token(user["id"])}), 201


@app.post("/auth/login")
def login():
    data = request.get_json(force=True, silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    with db() as conn:
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401
    return jsonify({"user": public(user), "token": issue_token(user["id"])})


@app.get("/auth/me")
def me():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return jsonify({"error": "Login required"}), 401
    token_hash = hashlib.sha256(auth[7:].encode()).hexdigest()
    with db() as conn:
        user = conn.execute(
            "SELECT u.* FROM tokens t JOIN users u ON u.id=t.user_id WHERE t.token_hash=?",
            (token_hash,),
        ).fetchone()
    if not user:
        return jsonify({"error": "Session expired — please log in again"}), 401
    return jsonify({"user": public(user)})


@app.post("/auth/logout")
def logout():
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        with db() as conn:
            conn.execute(
                "DELETE FROM tokens WHERE token_hash=?",
                (hashlib.sha256(auth[7:].encode()).hexdigest(),),
            )
    return jsonify({"message": "Logged out"})


@app.post("/users")
def create_user():
    return register()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
