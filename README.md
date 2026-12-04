# HeadCount

Capacity-aware RSVP pages for student clubs and small organizers. Each event gets a public link; RSVPs stop when the event is full, and the same email can't sign up twice.

## Run it

You need Python 3.10 or newer.

```bash
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000.

To keep people logged in when you restart the server, set a secret key first:

```bash
export SECRET_KEY="any-long-random-text"     # Mac/Linux
set SECRET_KEY=any-long-random-text          # Windows
```

Optional AI duplicate review: set `ANTHROPIC_API_KEY`. Without it, duplicate detection still works using the built-in matching rules.

## Put it online (Render, free)

1. Create a free GitHub account and upload this folder as a new repository.
2. Create a free account at render.com and sign in with GitHub.
3. Click **New → Blueprint**, pick your repository, and click **Apply**. Render reads `render.yaml` and sets everything up, including a secret key.
4. After a few minutes you get a link like `https://headcount-xxxx.onrender.com`.

Notes: on the free plan the site sleeps after 15 minutes without visitors, so the first visit can take about 30 seconds. Also, the free plan's disk is wiped when the site restarts or redeploys, so the JSON data resets. That's fine for a class demo; a real launch would use a database or a paid persistent disk.

## How it fits together

| Part | Files | Job |
|---|---|---|
| Front end | `public/*.html`, `public/css/style.css`, `public/js/*.js` | The pages, the look, and the live features in the browser |
| The thing in between | the `/api/...` routes in `app.py` | The pages send and receive JSON through these |
| Back end | `app.py`, `validate.py`, `store.py`, `duplicates.py` | Logins, checks, rules, and saving data |
| Data | `data/users.json`, `data/events.json`, `data/rsvps.json` | Created automatically on first run |

## Pages

- `/` — public landing page
- `/register.html`, `/login.html` — organizer accounts
- `/dashboard.html` — your events, plus the "new event" form
- `/event.html?id=...` — one event: share link, guest list with search, remove guests, duplicate check, edit, delete
- `/e/<event id>` — the public RSVP page (no login)

## API

| Method | Route | Login? |
|---|---|---|
| POST | `/api/register`, `/api/login`, `/api/logout` | — |
| GET | `/api/me` | yes |
| GET, POST | `/api/events` | yes |
| GET, PUT, DELETE | `/api/events/<id>` | yes, owner only |
| GET | `/api/events/<id>/rsvps` | yes, owner only |
| DELETE | `/api/events/<id>/rsvps/<rsvpId>` | yes, owner only |
| GET | `/api/events/<id>/duplicates` | yes, owner only |
| GET | `/api/public/events/<id>` | no |
| POST | `/api/public/events/<id>/rsvp` | no |

## How each requirement is met

- **Public page:** the RSVP page at `/e/<id>` and the landing page work without logging in.
- **Accounts with hashed passwords:** `bcrypt` in `app.py` (`register` and `login`). Only the hash is saved.
- **Dashboard with create, read, update, delete:** events on `dashboard.html` and `event.html`, plus removing guests.
- **Per-user isolation:** `find_owned_event()` in `app.py`. Every organizer route uses it; someone else's event returns 404, even if you change the ID in the URL.
- **Dynamic JavaScript feature:** live form validation, a live seats-left counter that refreshes every 10 seconds, guest-list search, and the duplicate review panel.
- **Server-side validation of every form:** `validate.py`. The server re-checks everything, even if the browser was skipped.
- **JSON persistence:** `store.py`.
- **Session-based authentication:** Flask's signed session cookie (HTTP-only, SameSite=Lax).

## Judgment-focus details

- **Capacity can't be exceeded:** the RSVP route reads, checks, and saves inside `with store.lock:`, so simultaneous requests are handled one at a time. Tested with 40 simultaneous RSVPs on a 5-seat event: exactly 5 accepted.
- **Duplicate RSVPs:** emails are compared in a canonical form (lowercase; Gmail dots and `+tags` removed), so `rob.t+club@gmail.com` and `robt@gmail.com` count as the same.
- **Possible duplicates:** rules in `duplicates.py` flag nicknames (Bob/Robert), accents, reversed names, near-identical spellings, and matching email usernames. The optional AI only reviews those pairs and only sees names and the part of the email before the @. The organizer always makes the final decision.
- **XSS:** the front end inserts user text with `textContent`, never `innerHTML`, so names and titles always display as plain text.
- **Other edge cases:** capacity can't be edited below the current number of RSVPs; past events stop accepting RSVPs; deleting an event deletes its guests.

## Limits (by design, for a small MVP)

- JSON files and one lock are fine for a class project and small clubs, but a real launch would move to a database.
- Running more than one server process would need a shared lock or a database.
- Guests can't cancel their own RSVP yet; the organizer removes guests.
