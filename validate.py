"""validate.py — server-side checks for every form.

The browser also checks forms, but anyone can skip the browser and send
requests straight to the server, so the server never trusts what it gets.

Each function returns (errors, data):
  errors = None if everything is fine, otherwise {"field": "message"}
  data   = the cleaned-up values to save
"""

import re

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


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
    elif len(password) > 72:  # bcrypt only uses the first 72 bytes
        errors["password"] = "Password must be 72 characters or fewer."

    return _finish(errors, {"name": name, "email": email, "password": password})


def validate_login(body):
    errors = {}
    email = _str(body.get("email")).lower()
    password = body.get("password") if isinstance(body.get("password"), str) else ""
    if not email:
        errors["email"] = "Email is required."
    if not password:
        errors["password"] = "Password is required."
    return _finish(errors, {"email": email, "password": password})
