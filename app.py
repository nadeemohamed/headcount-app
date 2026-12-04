"""
Pages (HTML/CSS/JS) live in /public and are sent as-is.
Data moves between the pages and this server through the routes under /api,
which always answer in JSON. That API is "the thing in between".

Run it:  python app.py   then open http://localhost:5000
"""

import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import bcrypt
from flask import Flask, jsonify, request, send_from_directory, session

import store
import validate as v
from duplicates import find_possible_duplicates

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")

app = Flask(__name__, static_folder=PUBLIC_DIR, static_url_path="")

# The secret key signs the login cookie so nobody can fake one.
# It comes from an environment variable, never from the code.
secret = os.environ.get("SECRET_KEY")
if not secret:
    print("WARNING: SECRET_KEY is not set. Using a random key; everyone is logged out on restart.")
    secret = secrets.token_hex(32)

app.config.update(
    SECRET_KEY=secret,                      # signs the session cookie
    SESSION_COOKIE_HTTPONLY=True,           # JavaScript in the page can't read the cookie
    SESSION_COOKIE_SAMESITE="Lax",          # other websites can't send requests with it
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=20 * 1024,           # reject huge requests
)

store.ensure_files()


# ---------- Helpers ----------

def new_id():
    return str(uuid.uuid4())  # a long random id: event links can't be guessed


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def body():
    """The JSON the browser sent, or {} if it sent something else."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def login_required(view):
    """Put @login_required above a route to block visitors who aren't logged in."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify(error="Please log in."), 401
        return view(*args, **kwargs)
    return wrapper


def public_user(u):
    """The safe parts of a user to send back (never the password hash)."""
    return {"id": u["id"], "name": u["name"], "email": u["email"]}


def start_session(user):
    session.clear()            # throw away any old session data first
    session.permanent = True
    session["user_id"] = user["id"]


def find_owned_event(event_id):
    """Per-user data isolation lives here. Returns the event only if the
    logged-in user owns it. Someone else's event gets the same 404 as one
    that doesn't exist, so nobody can even learn that it exists."""
    for e in store.read("events"):
        if e["id"] == event_id and e["ownerId"] == session.get("user_id"):
            return e
    return None


def not_found():
    return jsonify(error="Event not found."), 404


def count_rsvps(event_id, rsvps=None):
    """How many people RSVPed to this event."""
    rsvps = store.read("rsvps") if rsvps is None else rsvps
    return sum(1 for r in rsvps if r["eventId"] == event_id)


def event_for_owner(e, rsvp_count):
    """The event info sent to its organizer, plus a few calculated numbers."""
    return {
        "id": e["id"], "title": e["title"], "description": e["description"],
        "location": e["location"], "date": e["date"], "capacity": e["capacity"],
        "rsvpCount": rsvp_count, "seatsLeft": max(0, e["capacity"] - rsvp_count),
        "isPast": v.is_past(e), "createdAt": e.get("createdAt"),
    }


# ---------- Accounts ----------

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


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/me")
@login_required
def me():
    """Who is logged in? Protected pages call this first."""
    user = next((u for u in store.read("users") if u["id"] == session["user_id"]), None)
    if not user:
        session.clear()
        return jsonify(error="Please log in."), 401
    return jsonify(user=public_user(user))


# ---------- Organizer: events (login required, own events only) ----------

@app.get("/api/events")
@login_required
def list_events():
    rsvps = store.read("rsvps")
    mine = [e for e in store.read("events") if e["ownerId"] == session["user_id"]]
    mine.sort(key=lambda e: e["date"])
    return jsonify(events=[event_for_owner(e, count_rsvps(e["id"], rsvps)) for e in mine])


@app.post("/api/events")
@login_required
def create_event():
    errors, data = v.validate_event(body())
    if errors:
        return jsonify(errors=errors), 400

    # The owner comes from the session, NEVER from what the browser sends.
    event = {"id": new_id(), "ownerId": session["user_id"], **data, "createdAt": now_iso()}
    with store.lock:
        events = store.read("events")
        events.append(event)
        store.write("events", events)
    return jsonify(event=event_for_owner(event, 0)), 201


@app.get("/api/events/<event_id>")
@login_required
def get_event(event_id):
    event = find_owned_event(event_id)
    if not event:
        return not_found()
    return jsonify(event=event_for_owner(event, count_rsvps(event_id)))


@app.put("/api/events/<event_id>")
@login_required
def update_event(event_id):
    with store.lock:  # so nobody RSVPs between our capacity check and the save
        event = find_owned_event(event_id)
        if not event:
            return not_found()
        current = count_rsvps(event_id)
        errors, data = v.validate_event(body(), min_capacity=max(1, current))
        if errors:
            return jsonify(errors=errors), 400

        events = store.read("events")
        for i, e in enumerate(events):
            if e["id"] == event_id:
                events[i] = {**e, **data, "updatedAt": now_iso()}
                updated = events[i]
        store.write("events", events)
    return jsonify(event=event_for_owner(updated, current))


@app.delete("/api/events/<event_id>")
@login_required
def delete_event(event_id):
    with store.lock:
        if not find_owned_event(event_id):
            return not_found()
        store.write("events", [e for e in store.read("events") if e["id"] != event_id])
        store.write("rsvps", [r for r in store.read("rsvps") if r["eventId"] != event_id])  # its guests too
    return jsonify(ok=True)


# ---------- Organizer: guest list ----------

@app.get("/api/events/<event_id>/rsvps")
@login_required
def list_rsvps(event_id):
    if not find_owned_event(event_id):
        return not_found()
    guests = [
        {"id": r["id"], "name": r["name"], "email": r["email"], "createdAt": r["createdAt"]}
        for r in store.read("rsvps") if r["eventId"] == event_id
    ]
    return jsonify(rsvps=guests)


@app.delete("/api/events/<event_id>/rsvps/<rsvp_id>")
@login_required
def remove_rsvp(event_id, rsvp_id):
    with store.lock:
        event = find_owned_event(event_id)
        if not event:
            return not_found()
        rsvps = store.read("rsvps")
        remaining = [r for r in rsvps if not (r["id"] == rsvp_id and r["eventId"] == event_id)]
        if len(remaining) == len(rsvps):
            return jsonify(error="Guest not found."), 404
        store.write("rsvps", remaining)
    return jsonify(ok=True, seatsLeft=event["capacity"] - count_rsvps(event_id, remaining))


@app.get("/api/events/<event_id>/duplicates")
@login_required
def duplicates(event_id):
    if not find_owned_event(event_id):
        return not_found()
    guests = [r for r in store.read("rsvps") if r["eventId"] == event_id]
    return jsonify(find_possible_duplicates(guests))


# ---------- Public: anyone with the link (no login) ----------

@app.get("/api/public/events/<event_id>")
def public_event(event_id):
    event = next((e for e in store.read("events") if e["id"] == event_id), None)
    if not event:
        return not_found()
    count = count_rsvps(event_id)
    # Only public info: no owner id, no guest list.
    return jsonify(event={
        "id": event["id"], "title": event["title"], "description": event["description"],
        "location": event["location"], "date": event["date"], "capacity": event["capacity"],
        "seatsLeft": max(0, event["capacity"] - count), "isPast": v.is_past(event),
    })


@app.post("/api/public/events/<event_id>/rsvp")
def rsvp(event_id):
    errors, data = v.validate_rsvp(body())

    # IMPORTANT: the lock makes read -> check -> write happen for ONE request
    # at a time, so two people can never both take the last seat.
    with store.lock:
        event = next((e for e in store.read("events") if e["id"] == event_id), None)
        if not event:
            return not_found()
        if v.is_past(event):
            return jsonify(error="This event has already happened."), 400
        if errors:
            return jsonify(errors=errors), 400

        rsvps = store.read("rsvps")
        guests = [r for r in rsvps if r["eventId"] == event_id]

        if len(guests) >= event["capacity"]:
            return jsonify(error="Sorry, this event is full.", seatsLeft=0), 409

        canonical = v.canonical_email(data["email"])
        if any(r["canonicalEmail"] == canonical for r in guests):
            return jsonify(errors={"email": "This email has already RSVPed to this event."}), 409

        rsvps.append({
            "id": new_id(), "eventId": event_id, "name": data["name"], "email": data["email"],
            "canonicalEmail": canonical, "createdAt": now_iso(),
        })
        store.write("rsvps", rsvps)
        seats_left = event["capacity"] - len(guests) - 1

    return jsonify(message="You're in! See you there.", seatsLeft=seats_left), 201

# ---------- Pages & errors ----------

@app.get("/")
def home():
    return send_from_directory(PUBLIC_DIR, "index.html")


@app.get("/e/<event_id>")
def rsvp_page(event_id):
    return send_from_directory(PUBLIC_DIR, "rsvp.html")


@app.errorhandler(404)
def page_not_found(err):
    if request.path.startswith("/api/"):
        return jsonify(error="Not found."), 404
    return send_from_directory(PUBLIC_DIR, "404.html"), 404


@app.errorhandler(413)
def too_large(err):
    return jsonify(error="Request is too large."), 413


@app.errorhandler(500)
def server_error(err):
    return jsonify(error="Something went wrong on our side."), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=False)