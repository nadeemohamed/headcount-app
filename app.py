import os
import secrets                                   # NEW
import uuid                                      # NEW
from datetime import datetime, timedelta, timezone  # NEW

import bcrypt                                    # NEW
from flask import Flask, jsonify, request, send_from_directory, session  # CHANGED

import store                                     # NEW
import validate as v                             # NEW

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")

app = Flask(__name__, static_folder=PUBLIC_DIR, static_url_path="")

# NEW: the secret key signs the login cookie so nobody can fake one.
# It comes from an environment variable, never from the code.
secret = os.environ.get("SECRET_KEY")
if not secret:
    print("WARNING: SECRET_KEY is not set. Using a random key; everyone is logged out on restart.")
    secret = secrets.token_hex(32)

# NEW: security settings
app.config.update(
    SECRET_KEY=secret,                      # signs the session cookie
    SESSION_COOKIE_HTTPONLY=True,           # JavaScript in the page can't read the cookie
    SESSION_COOKIE_SAMESITE="Lax",          # other websites can't send requests with it
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=20 * 1024,           # reject huge requests
)

store.ensure_files()                        # NEW: create the data folder and files


# ---------- Helpers (NEW) ----------

def new_id():
    return str(uuid.uuid4())  # a long random id


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def body():
    """The JSON the browser sent, or {} if it sent something else."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def public_user(u):
    """The safe parts of a user to send back (never the password hash)."""
    return {"id": u["id"], "name": u["name"], "email": u["email"]}


def start_session(user):
    session.clear()            # throw away any old session data first
    session.permanent = True
    session["user_id"] = user["id"]


# ---------- Accounts (NEW) ----------

@app.post("/api/register")
def register():
    errors, data = v.validate_registration(body())
    if errors:
        return jsonify(errors=errors), 400

    # Never store the real password, only its bcrypt hash.
    password_hash = bcrypt.hashpw(data["password"].encode(), bcrypt.gensalt()).decode()

    with store.lock:  # check-then-save as one step
        users = store.read("users")
        if any(u["email"] == data["email"] for u in users):
            return jsonify(errors={"email": "An account with this email already exists."}), 409
        user = {"id": new_id(), "name": data["name"], "email": data["email"],
                "passwordHash": password_hash, "createdAt": now_iso()}
        users.append(user)
        store.write("users", users)

    start_session(user)
    return jsonify(user=public_user(user)), 201


@app.post("/api/login")
def login():
    errors, data = v.validate_login(body())
    if errors:
        return jsonify(errors=errors), 400

    user = next((u for u in store.read("users") if u["email"] == data["email"]), None)
    ok = user is not None and bcrypt.checkpw(data["password"].encode(), user["passwordHash"].encode())
    if not ok:
        # Same message either way, so attackers can't find out which emails have accounts.
        return jsonify(error="Incorrect email or password."), 401

    start_session(user)
    return jsonify(user=public_user(user))


# ---------- Pages ----------

@app.get("/")
def home():
    return send_from_directory(PUBLIC_DIR, "index.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=False)