// event.js — one event's management page: details, share link,
// seats counter, edit and delete.

const eventId = new URLSearchParams(location.search).get('id');
const editForm = document.getElementById('edit-form');

let currentEvent = null;

// ---------- Event details ----------

function showEvent(ev) {
  currentEvent = ev;
  document.title = `${ev.title} — HeadCount`;
  document.getElementById('ev-title').textContent = ev.title;
  document.getElementById('ev-meta').textContent =
    `${formatDate(ev.date)} · ${ev.location}${ev.isPast ? ' · This event has passed' : ''}`;
  renderSeats(document.getElementById('seats'), ev.seatsLeft, ev.capacity);

  const url = `${location.origin}/e/${encodeURIComponent(ev.id)}`;
  document.getElementById('public-link').value = url;
  document.getElementById('open-link').href = url;
}

function fillEditForm(ev) {
  const f = editForm.elements;
  f.title.value = ev.title;
  f.description.value = ev.description;
  f.location.value = ev.location;
  f.date.value = ev.date;
  f.capacity.value = ev.capacity;
}

// ---------- Edit ----------

const validateAll = liveValidate(editForm, {
  title: rules.maxLen('Title', 100),
  description: rules.maxLen('Description', 1000, false),
  location: rules.maxLen('Location', 150),
  date: rules.futureDate,
  // Capacity can't go below the number of people who already RSVPed.
  capacity: (v) => rules.capacity(Math.max(1, currentEvent ? currentEvent.rsvpCount : 1))(v),
});

editForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  clearErrors(editForm);
  if (!validateAll()) return;
  const f = editForm.elements;
  const button = editForm.querySelector('button[type=submit]');
  button.disabled = true;
  const { ok, data } = await api(`/api/events/${encodeURIComponent(eventId)}`, {
    method: 'PUT',
    body: {
      title: f.title.value, description: f.description.value, location: f.location.value,
      date: f.date.value, capacity: f.capacity.value,
    },
  });
  button.disabled = false;
  if (!ok) return showServerErrors(editForm, data);
  showEvent(data.event);
  setFormMessage(editForm, 'Saved.', 'ok');
});

// ---------- Copy link + delete ----------

document.getElementById('copy-link').addEventListener('click', async (e) => {
  const input = document.getElementById('public-link');
  try { await navigator.clipboard.writeText(input.value); }
  catch { input.select(); document.execCommand('copy'); }
  e.target.textContent = 'Copied!';
  setTimeout(() => (e.target.textContent = 'Copy'), 1500);
});

document.getElementById('delete-event').addEventListener('click', async () => {
  if (!currentEvent) return;
  if (!confirm(`Delete "${currentEvent.title}" and its whole guest list? This can't be undone.`)) return;
  const { ok, data } = await api(`/api/events/${encodeURIComponent(eventId)}`, { method: 'DELETE' });
  if (ok) location.href = '/dashboard.html';
  else alert(data.error || 'Could not delete this event.');
});

// ---------- Start ----------

(async function init() {
  const user = await requireUser();
  if (!user) return;
  if (!eventId) { document.getElementById('not-found').hidden = false; return; }

  const { ok, data } = await api(`/api/events/${encodeURIComponent(eventId)}`);
  if (!ok) { document.getElementById('not-found').hidden = false; return; }

  document.getElementById('page').hidden = false;
  showEvent(data.event);
  fillEditForm(data.event);
})();
