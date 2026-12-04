"""race_test.py — fires many RSVPs at ONE event at the exact same moment,
then checks the event never ends up with more guests than seats.

Run it from the project folder:   python tests/race_test.py

It uses a temporary folder for its data, so your real data/ folder
is never touched.
"""

import os
import shutil
import sys
import tempfile
import threading
from datetime import datetime, timedelta

# Let this file import app.py and store.py from the folder above.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import store
TEMP_DIR = tempfile.mkdtemp()
store.DATA_DIR = TEMP_DIR   # a throwaway folder, deleted at the end

from app import app

import logging
app.logger.disabled = True                     # hide the long error printouts;
logging.getLogger("werkzeug").disabled = True  # the summary below counts them

CAPACITY = 5     # seats in the test event
GUESTS = 40      # people trying to RSVP at the same moment

# 1. Create an organizer and a 5-seat event.
organizer = app.test_client()
organizer.post("/api/register", json={
    "name": "Race Tester", "email": "racetester@test.com", "password": "password123"})
next_week = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
event = organizer.post("/api/events", json={
    "title": "Race test", "location": "Room 1", "date": next_week, "capacity": str(CAPACITY),
}).get_json()["event"]

# 2. Prepare 40 guests. The "barrier" makes them all wait, then start together.
results = []
start_line = threading.Barrier(GUESTS)


def guest(number):
    client = app.test_client()
    start_line.wait()  # everyone waits here, then all go at once
    response = client.post(f"/api/public/events/{event['id']}/rsvp", json={
        "name": f"Guest {number}", "email": f"guest{number}@test.com"})
    results.append(response.status_code)


threads = [threading.Thread(target=guest, args=(i,)) for i in range(GUESTS)]
for t in threads:
    t.start()
for t in threads:
    t.join()   # wait for every guest to finish

# 3. Compare what the server said with what was actually saved.
saved = sum(1 for r in store.read("rsvps") if r["eventId"] == event["id"])
accepted = results.count(201)
refused = results.count(409)
errors = len(results) - accepted - refused

print(f"Seats in the event:       {CAPACITY}")
print(f"Guests who tried:         {GUESTS}")
print(f"Told 'You're in!' (201):  {accepted}")
print(f"Told 'event full' (409):  {refused}")
print(f"Server errors:            {errors}")
print(f"RSVPs actually saved:     {saved}")
print()
if accepted == CAPACITY and saved == CAPACITY and errors == 0:
    print("PASS: the event filled exactly to capacity, never more.")
else:
    print("FAIL: simultaneous RSVPs broke the rules:")
    if accepted > CAPACITY:
        print(f"  - {accepted} people were told 'You're in!' for only {CAPACITY} seats.")
    if saved != accepted:
        print(f"  - {accepted - saved} of the people told 'You're in!' were never actually saved.")
    if errors:
        print(f"  - {errors} requests crashed with a server error.")

shutil.rmtree(TEMP_DIR, ignore_errors=True)   # clean up the throwaway folder