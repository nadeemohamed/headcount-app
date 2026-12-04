# HeadCount

Capacity-aware RSVP pages for student clubs and small organizers. Each event gets a public link; RSVPs stop automatically when the event is full, and the same person can't sign up twice.

**Team members:** Nadeem Mohamed

**Tech stack:** HTML, CSS and JavaScript (front end), Python with Flask (back end), JSON files (storage), bcrypt and Flask sessions (authentication)

## Features

**For guests (no account needed)**
- Public RSVP page for each event at `/e/<event id>`
- Live seats-left counter that refreshes every 10 seconds
- Live form validation as you type
- RSVPs close automatically when the event is full or has already happened
- One RSVP per email per event, including Gmail tricks (`rob.t+club@gmail.com` counts as `robt@gmail.com`)

**For organizers (account required)**
- Register, log in and log out; passwords are hashed with bcrypt
- Dashboard to create, view, edit and delete your own events
- Shareable link for each event, with a copy button
- Guest list with live search by name or email
- Remove a guest to free up their seat
- "Possible duplicates" check that flags guests who may be the same person (for example Bob and Robert Tremblay); nothing is removed unless the organizer chooses to

**Security**
- Server-side validation of every form submission
- Per-user data isolation: organizers can only see and change their own events and guests
- User text is always displayed as plain text, preventing cross-site scripting (XSS)
- Simultaneous RSVPs are processed one at a time, so an event can never be overbooked
- No secrets in the code: the session key comes from an environment variable

## Setup and run

You need **Python 3.10 or newer**.

1. Download or clone this repository and open a terminal in the project folder (the one containing `app.py`).
2. Install the required packages:

   ```bash
   pip install -r requirements.txt
   ```

   If `pip` is not found, use `python -m pip install -r requirements.txt` (Windows) or `pip3 install -r requirements.txt` (Mac).

3. (Optional) Set a secret key so logins survive a server restart:

   ```bash
   # Windows PowerShell
   $env:SECRET_KEY="any-long-random-text"

   # Mac / Linux
   export SECRET_KEY="any-long-random-text"
   ```

   Without it, the app prints a warning and uses a random key, which logs everyone out on restart.

4. Start the server:

   ```bash
   python app.py
   ```

   (On Mac: `python3 app.py`.)

5. Open **http://localhost:5000** in your browser. Press **Ctrl + C** in the terminal to stop the server.

The `data` folder and its JSON files are created automatically on first run. They are listed in `.gitignore` and never committed.

### Optional: AI duplicate review

Set `ANTHROPIC_API_KEY` as an environment variable to have an AI model give a second opinion on possible duplicates. Without it, duplicate detection works with the built-in matching rules only. Only guest names and the part of each email before the `@` are sent.

## Testing

`tests/race_test.py` sends 40 RSVPs at the exact same moment to a 5-seat event and checks that exactly 5 are accepted and saved:

```bash
python tests/race_test.py
```

It uses a temporary folder, so your real `data` is never touched.

## Project structure

| Part | Files | Job |
|---|---|---|
| Front end | `public/*.html`, `public/css/style.css`, `public/js/*.js` | Pages, styling, and live features in the browser |
| API | the `/api/...` routes in `app.py` | JSON messages between the pages and the server |
| Back end | `app.py`, `validate.py`, `store.py`, `duplicates.py` | Login, rules, validation, saving data, duplicate detection |
| Data | `data/users.json`, `data/events.json`, `data/rsvps.json` | Created automatically on first run |
| Tests | `tests/race_test.py` | Proves simultaneous RSVPs can't overbook an event |
| Deployment | `render.yaml` | Instructions for hosting on Render |

## Pages

- `/`: public landing page
- `/register.html`, `/login.html`: organizer accounts
- `/dashboard.html`: your events, plus the "new event" form
- `/event.html?id=...`: one event: share link, guest list with search, duplicate check, edit, delete
- `/e/<event id>`: public RSVP page (no login)

## API

| Method | Route | Access |
|---|---|---|
| POST | `/api/register`, `/api/login`, `/api/logout` | anyone |
| GET | `/api/me` | logged in |
| GET, POST | `/api/events` | logged in (own events only) |
| GET, PUT, DELETE | `/api/events/<id>` | owner only |
| GET | `/api/events/<id>/rsvps` | owner only |
| DELETE | `/api/events/<id>/rsvps/<rsvpId>` | owner only |
| GET | `/api/events/<id>/duplicates` | owner only |
| GET | `/api/public/events/<id>` | anyone (public info only) |
| POST | `/api/public/events/<id>/rsvp` | anyone |

## Deploying to Render

1. Push this repository to GitHub.
2. On render.com, choose **New → Blueprint** and select the repository. Render reads `render.yaml`, generates a secret key, and starts the app with gunicorn (one worker, so the RSVP lock covers every request).

On the free plan, the disk is reset on every restart, so saved data does not persist. This is fine for a demo.

## Limitations

- JSON files and a single in-memory lock suit a small app; more traffic would need a real database.
- Running more than one server process would need a shared lock or a database.
- Event times are stored as local time without a time zone; a server in another time zone (such as UTC) may treat events as past or future a few hours off.
- Changing the shape of saved data (for example adding `canonicalEmail` to RSVPs) needs a migration for older records.
- Guests can't cancel their own RSVP; the organizer removes guests.