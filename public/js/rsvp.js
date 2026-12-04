// rsvp.js — the public RSVP page at /e/<event id>. No login needed.

const eventId = decodeURIComponent(location.pathname.split('/')[2] || '');
const form = document.getElementById('rsvp-form');
const seatsBox = document.getElementById('seats');
const closedBox = document.getElementById('closed');
const formCard = document.getElementById('form-card');
let capacity = 0;
let done = false;

function setOpen(ev) {
  renderSeats(seatsBox, ev.seatsLeft, ev.capacity);
  if (done) return;
  let reason = '';
  if (ev.isPast) reason = 'This event has already happened, so RSVPs are closed.';
  else if (ev.seatsLeft === 0) reason = 'This event is full. If someone cancels, a seat may open up, so check back later.';
  closedBox.hidden = !reason;
  closedBox.textContent = reason;
  formCard.hidden = !!reason;
}

async function loadEvent() {
  const { ok, data } = await api(`/api/public/events/${encodeURIComponent(eventId)}`);
  if (!ok) return null;
  return data.event;
}

const validateAll = liveValidate(form, {
  name: (v) => {
    v = v.trim();
    if (!v) return 'Name is required.';
    if (v.length < 2) return 'Please enter your full name.';
    return v.length > 80 ? 'Name must be 80 characters or fewer.' : '';
  },
  email: rules.email,
});

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  clearErrors(form);
  if (!validateAll()) return;

  const button = form.querySelector('button[type=submit]');
  button.disabled = true;
  const { ok, status, data } = await api(`/api/public/events/${encodeURIComponent(eventId)}/rsvp`, {
    method: 'POST',
    body: { name: form.elements.name.value, email: form.elements.email.value },
  });
  button.disabled = false;

  if (ok) {
    done = true;
    formCard.hidden = true;
    const success = document.getElementById('success');
    success.hidden = false;
    success.textContent = `${data.message} We saved a seat for ${form.elements.name.value.trim()}.`;
    renderSeats(seatsBox, data.seatsLeft, capacity);
    return;
  }

  showServerErrors(form, data);
  // The event filled up while this person was typing: refresh the counter.
  if (status === 409 && data.seatsLeft === 0) {
    const ev = await loadEvent();
    if (ev) setOpen(ev);
  }
});

(async function init() {
  const ev = await loadEvent();
  if (!ev) { document.getElementById('not-found').hidden = false; return; }

  capacity = ev.capacity;
  document.title = `RSVP: ${ev.title}`;
  document.getElementById('ev-title').textContent = ev.title;
  document.getElementById('ev-when').textContent = '🗓 ' + formatDate(ev.date);
  document.getElementById('ev-where').textContent = '📍 ' + ev.location;
  document.getElementById('ev-desc').textContent = ev.description;
  document.getElementById('page').hidden = false;
  setOpen(ev);

  // Keep the seats counter live while the page is open.
  setInterval(async () => {
    if (document.hidden) return;
    const latest = await loadEvent();
    if (latest) { capacity = latest.capacity; setOpen(latest); }
  }, 10000);
})();
