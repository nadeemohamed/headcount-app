"""validate.py — server-side checks for every form.

The browser also checks forms, but anyone can skip the browser and send
requests straight to the server, so the server never trusts what it gets.

Each function returns (errors, data):
  errors = None if everything is fine, otherwise {"field": "message"}
  data   = the cleaned-up values to save
"""

import re
from datetime import datetime

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")  # from <input type="datetime-local">


def _str(value):
    """Turn anything into a trimmed string ('' if it isn't a string)."""
    return value.strip() if isinstance(value, str) else ""


def _finish(errors, data):
    return (errors or None), data


def _check_email(email, errors):
    if not email:
        errors["email"] = "Email is required."
    elif len(email) > 254 or not EMAIL_RE.match(email):
        errors["email"] = "Please enter a valid email address."


def parse_event_date(text):
    """Event times are stored as local times like '2026-12-05T18:00'."""
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M")
    except (TypeError, ValueError):
        return None


def is_past(event):
    when = parse_event_date(event.get("date"))
    return when is None or when <= datetime.now()


def validate_registration(body):
    errors = {}
    name = _str(body.get("name"))
    email = _str(body.get("email")).lower()
    password = body.get("password") if isinstance(body.get("password"), str) else ""

    if not name:
        errors["name"] = "Name is required."
    elif len(name) > 80:
        errors["name"] = "Name must be 80 characters or fewer."
    _check_email(email, errors)
    if len(password) < 8:
        errors["password"] = "Password must be at least 8 characters."
    elif len(password.encode("utf-8")) > 72:  # bcrypt accepts at most 72 BYTES
        errors["password"] = "Password is too long (accents and emoji count double or more)."

    return _finish(errors, {"name": name, "email": email, "password": password})


def validate_login(body):
    errors = {}
    email = _str(body.get("email")).lower()
    password = body.get("password") if isinstance(body.get("password"), str) else ""
    if not email:
        errors["email"] = "Email is required."
    if not password:
        errors["password"] = "Password is required."
    elif len(password.encode("utf-8")) > 72:  # bcrypt accepts at most 72 BYTES
        errors["password"] = "Password is too long."
    return _finish(errors, {"email": email, "password": password})


def validate_event(body, min_capacity=1):
    """min_capacity: when editing, capacity can't drop below existing RSVPs."""
    errors = {}
    title = _str(body.get("title"))
    description = _str(body.get("description"))
    location = _str(body.get("location"))
    date = _str(body.get("date"))
    capacity_text = str(body.get("capacity", "")).strip()

    if not title:
        errors["title"] = "Title is required."
    elif len(title) > 100:
        errors["title"] = "Title must be 100 characters or fewer."

    if len(description) > 1000:
        errors["description"] = "Description must be 1000 characters or fewer."

    if not location:
        errors["location"] = "Location is required."
    elif len(location) > 150:
        errors["location"] = "Location must be 150 characters or fewer."

    when = parse_event_date(date) if DATETIME_RE.match(date) else None
    if when is None:
        errors["date"] = "Please choose a valid date and time."
    elif when <= datetime.now():
        errors["date"] = "The event must be in the future."

    capacity = 0
    if not capacity_text.isdigit() or int(capacity_text) < 1:
        errors["capacity"] = "Capacity must be a whole number of at least 1."
    else:
        capacity = int(capacity_text)
        if capacity > 10000:
            errors["capacity"] = "Capacity must be 10,000 or fewer."
        elif capacity < min_capacity:
            errors["capacity"] = f"Capacity can't be lower than the {min_capacity} people who already RSVPed."

    return _finish(errors, {
        "title": title, "description": description, "location": location,
        "date": date, "capacity": capacity,
    })

def validate_rsvp(body):
    errors = {}
    name = _str(body.get("name"))
    email = _str(body.get("email")).lower()

    if not name:
        errors["name"] = "Name is required."
    elif len(name) < 2:
        errors["name"] = "Please enter your full name."
    elif len(name) > 80:
        errors["name"] = "Name must be 80 characters or fewer."
    _check_email(email, errors)

    return _finish(errors, {"name": name, "email": email})

def canonical_email(email):
    """Gmail ignores dots and anything after '+', so these are one inbox:
    nadeem.m@gmail.com, nadeemm+club@gmail.com, NadeemM@googlemail.com"""
    email = str(email).strip().lower()
    if "@" not in email:
        return email
    local, domain = email.rsplit("@", 1)
    if domain == "googlemail.com":
        domain = "gmail.com"
    if domain == "gmail.com":
        local = local.split("+")[0].replace(".", "")
    return f"{local}@{domain}"