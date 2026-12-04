// event.js — one event's management page: details, guest list, search,
// remove guests, duplicate check, edit and delete.

const eventId = new URLSearchParams(location.search).get('id');
const editForm = document.getElementById('edit-form');
const searchBox = document.getElementById('search');
const rowsBody = document.getElementById('guest-rows');
const guestEmpty = document.getElementById('guest-empty');
const guestCount = document.getElementById('guest-count');

let currentEvent = null;
let guests = [];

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

// ---------- Guest list + live search ----------

function renderGuests() {
  const q = searchBox.value.trim().toLowerCase();
  const shown = guests.filter((g) => !q || g.name.toLowerCase().includes(q) || g.email.toLowerCase().includes(q));

  rowsBody.replaceChildren();
  for (const g of shown) {
    const removeBtn = el('button', { className: 'btn btn-sm btn-danger', type: 'button' }, 'Remove');
    removeBtn.addEventListener('click', () => removeGuest(g));
    rowsBody.append(el('tr', {},
      el('td', {}, g.name),
      el('td', {}, g.email),
      el('td', { className: 'muted small' }, new Date(g.createdAt).toLocaleDateString()),
      el('td', { className: 'actions' }, removeBtn)
    ));
  }

  guestCount.textContent = q ? `Showing ${shown.length} of ${guests.length}` : `${guests.length} guest${guests.length === 1 ? '' : 's'}`;
  guestEmpty.hidden = shown.length > 0;
  guestEmpty.textContent = guests.length === 0 ? 'No RSVPs yet. Share the link to get started.' : 'No guests match your search.';
}

searchBox.addEventListener('input', renderGuests);

async function loadGuests() {
  const { ok, data } = await api(`/api/events/${encodeURIComponent(eventId)}/rsvps`);
  if (ok) { guests = data.rsvps; renderGuests(); }
}

async function refreshEvent() {
  const { ok, data } = await api(`/api/events/${encodeURIComponent(eventId)}`);
  if (ok) showEvent(data.event);
}

async function removeGuest(g) {
  if (!confirm(`Remove ${g.name} from the guest list? Their seat will open up.`)) return;
  const { ok, data } = await api(`/api/events/${encodeURIComponent(eventId)}/rsvps/${encodeURIComponent(g.id)}`, { method: 'DELETE' });
  if (!ok) return alert(data.error || 'Could not remove this guest.');
  guests = guests.filter((x) => x.id !== g.id);
  renderGuests();
  refreshEvent();
  // Drop any duplicate suggestions that mention this guest.
  document.querySelectorAll(`.dup-pair[data-ids~="${CSS.escape(g.id)}"]`).forEach((n) => n.remove());
}

// ---------- Possible duplicates ----------

function personBlock(p) {
  return el('div', { className: 'dup-person' }, el('strong', {}, p.name), p.email);
}

async function checkDuplicates() {
  const box = document.getElementById('dup-results');
  const button = document.getElementById('check-dups');
  button.disabled = true;
  box.replaceChildren(el('p', { className: 'muted small' }, 'Checking…'));

  const { ok, data } = await api(`/api/events/${encodeURIComponent(eventId)}/duplicates`);
  button.disabled = false;
  box.replaceChildren();

  if (!ok) return box.append(el('p', { className: 'notice error' }, data.error || 'Check failed.'));
  if (data.pairs.length === 0) return box.append(el('p', { className: 'notice ok' }, 'No possible duplicates found.'));

  box.append(el('p', { className: 'small muted' },
    `${data.pairs.length} possible match${data.pairs.length === 1 ? '' : 'es'}` +
    (data.aiUsed ? ' · reviewed by AI' : ' · found by matching rules')));

  for (const pair of data.pairs) {
    const card = el('div', { className: 'dup-pair' });
    card.dataset.ids = `${pair.a.id} ${pair.b.id}`;

    const reasons = el('ul', { className: 'dup-reasons' });
    pair.reasons.forEach((r) => reasons.append(el('li', {}, r)));

    let aiNote = null;
    if (pair.ai) {
      aiNote = el('div', { className: 'dup-ai' + (pair.ai.likelySame ? '' : ' no') },
        (pair.ai.likelySame ? 'AI: likely the same person. ' : 'AI: probably different people. ') + pair.ai.reason);
    }

    const keep = el('button', { className: 'btn btn-sm', type: 'button' }, 'Keep both');
    keep.addEventListener('click', () => card.remove());
    const removeA = el('button', { className: 'btn btn-sm btn-danger', type: 'button' }, `Remove ${pair.a.name}`);
    removeA.addEventListener('click', () => removeGuest(pair.a));
    const removeB = el('button', { className: 'btn btn-sm btn-danger', type: 'button' }, `Remove ${pair.b.name}`);
    removeB.addEventListener('click', () => removeGuest(pair.b));

    card.append(el('div', { className: 'dup-people' }, personBlock(pair.a), personBlock(pair.b)), reasons);
    if (aiNote) card.append(aiNote);
    card.append(el('div', { className: 'dup-actions' }, keep, removeA, removeB));
    box.append(card);
  }
}

document.getElementById('check-dups').addEventListener('click', checkDuplicates);

// ---------- Edit ----------

const validateAll = liveValidate(editForm, {
  title: rules.maxLen('Title', 100),
  description: rules.maxLen('Description', 1000, false),
  location: rules.maxLen('Location', 150),
  date: rules.futureDate,
  capacity: (v) => rules.capacity(Math.max(1, guests.length))(v),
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
  await loadGuests();
})();
