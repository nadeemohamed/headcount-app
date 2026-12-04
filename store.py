"""store.py — the "notebook". Reads and writes the JSON files in /data.

Flask can handle several requests at the same time (in different threads).
If two people RSVP at the exact same moment, both could read "1 seat left"
and both get saved. To stop that, every "read -> check -> write" step is
wrapped in `with store.lock:` so only one request can do it at a time.
"""

import json
import os
import threading

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
FILES = {"users": "users.json", "events": "events.json", "rsvps": "rsvps.json"}

# One lock for all the files. Simple, and plenty fast for a small app.
lock = threading.RLock()


def _path(name):
    if name not in FILES:
        raise ValueError(f"Unknown collection: {name}")
    return os.path.join(DATA_DIR, FILES[name])


def ensure_files():
    """Create the data folder and empty files the first time the app runs."""
    os.makedirs(DATA_DIR, exist_ok=True)
    for name in FILES:
        path = _path(name)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write("[]")


def read(name):
    ensure_files()
    with open(_path(name), encoding="utf-8") as f:
        text = f.read()
    return json.loads(text or "[]")


def write(name, data):
    """Write to a temporary file, then swap it in. If the server crashes
    mid-write, the real file is never left half-written."""
    ensure_files()
    path = _path(name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
