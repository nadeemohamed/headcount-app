// dashboard.js — list the organizer's events and create new ones.

const list = document.getElementById('event-list');
const form = document.getElementById('event-form');

function eventCard(ev) {
  let status;
  if (ev.isPast) status = el('span', { className: 'pill past' }, 'Past');
  else if (ev.seatsLeft === 0) status = el('span', { className: 'pill full' }, 'Full');
  else status = el('span', { className: 'pill' }, `${ev.seatsLeft} left`);

  const link = el('a', { className: 'btn btn-sm', href: `/event.html?id=${encodeURIComponent(ev.id)}` }, 'Manage');

  return el('article', { className: 'card event-item' },
    el('div', {},
      el('h3', {}, ev.title),
      el('div', { className: 'event-meta' }, `${formatDate(ev.date)} · ${ev.location}`),
      el('div', { className: 'event-meta' }, `${ev.rsvpCount} / ${ev.capacity} RSVPs `, status)
    ),
    link
  );
}

async function loadEvents() {
  const { ok, data } = await api('/api/events');
  list.replaceChildren();
  if (!ok) {
    list.append(el('p', { className: 'notice error' }, data.error || 'Could not load your events.'));
    return;
  }
  if (data.events.length === 0) {
    list.append(el('div', { className: 'card empty' },
      el('h3', {}, 'No events yet'),
      el('p', { className: 'small' }, 'Create your first one with the form.')));
    return;
  }
  data.events.forEach((ev) => list.append(eventCard(ev)));
}

// Live character counter for the description.
const desc = form.elements.description;
const descCount = document.getElementById('desc-count');
desc.addEventListener('input', () => { descCount.textContent = desc.value.length; });

form.elements.date.min = nowForInput();

const validateAll = liveValidate(form, {
  title: rules.maxLen('Title', 100),
  description: rules.maxLen('Description', 1000, false),
  location: rules.maxLen('Location', 150),
  date: rules.futureDate,
  capacity: rules.capacity(1),
});

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  clearErrors(form);
  if (!validateAll()) return;

  const f = form.elements;
  const button = form.querySelector('button[type=submit]');
  button.disabled = true;
  const { ok, data } = await api('/api/events', {
    method: 'POST',
    body: {
      title: f.title.value, description: f.description.value, location: f.location.value,
      date: f.date.value, capacity: f.capacity.value,
    },
  });
  button.disabled = false;

  if (!ok) return showServerErrors(form, data);
  form.reset();
  descCount.textContent = '0';
  setFormMessage(form, 'Event created! Open it to copy the link.', 'ok');
  loadEvents();
});

requireUser().then((user) => { if (user) loadEvents(); });
