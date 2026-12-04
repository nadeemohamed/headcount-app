// common.js — small helpers used by every page.
//
// SAFETY RULE for this whole front end: user-written text (names, titles,
// descriptions) is only ever put on the page with `textContent`, never with
// `innerHTML`. textContent shows text as plain letters, so a guest named
// "<script>alert(1)</script>" just appears as that text and never runs.
// That is how we prevent cross-site scripting (XSS).

// Send a request to our server's API and get JSON back.
async function api(url, options = {}) {
  const res = await fetch(url, {
    method: options.method || 'GET',
    headers: options.body ? { 'Content-Type': 'application/json' } : {},
    body: options.body ? JSON.stringify(options.body) : undefined,
    credentials: 'same-origin',
  });
  let data = {};
  try { data = await res.json(); } catch (e) { /* empty response */ }
  return { ok: res.ok, status: res.status, data };
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

// Build an element: el('p', { className: 'muted' }, 'Hello')
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  for (const child of children) {
    if (child == null) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function formatDate(value) {
  const d = new Date(value);
  if (isNaN(d)) return value;
  return d.toLocaleString(undefined, {
    weekday: 'short', month: 'short', day: 'numeric', year: 'numeric',
    hour: 'numeric', minute: '2-digit',
  });
}

// Value for <input type="datetime-local" min="..."> = right now, local time.
function nowForInput() {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}

// ----- Form error helpers -----

function setFieldError(form, field, message) {
  const box = form.querySelector(`[data-error-for="${field}"]`);
  if (box) box.textContent = message || '';
  const input = form.elements[field];
  if (input) {
    input.classList.toggle('invalid', !!message);
    input.setAttribute('aria-invalid', message ? 'true' : 'false');
  }
}

function setFormMessage(form, message, kind = 'error') {
  const box = form.querySelector('.form-message');
  if (!box) return;
  box.textContent = message || '';
  box.className = 'form-message ' + kind;
}

function clearErrors(form) {
  form.querySelectorAll('[data-error-for]').forEach((b) => (b.textContent = ''));
  form.querySelectorAll('.invalid').forEach((i) => i.classList.remove('invalid'));
  setFormMessage(form, '');
}

// Show the errors the SERVER sent back (it always re-checks everything).
function showServerErrors(form, data) {
  if (data.errors) {
    for (const [field, msg] of Object.entries(data.errors)) setFieldError(form, field, msg);
    setFormMessage(form, 'Please fix the highlighted fields.');
  } else {
    setFormMessage(form, data.error || 'Something went wrong. Please try again.');
  }
}

// Live validation: check each field as the user types.
// rules = { fieldName: (value, form) => 'error message' or '' }
// Returns a function that checks every field and returns true if all pass.
function liveValidate(form, rules) {
  const touched = new Set();
  for (const name of Object.keys(rules)) {
    const input = form.elements[name];
    if (!input) continue;
    const check = () => setFieldError(form, name, rules[name](input.value, form));
    input.addEventListener('blur', () => { touched.add(name); check(); });
    input.addEventListener('input', () => { if (touched.has(name)) check(); });
  }
  return function validateAll() {
    let ok = true;
    for (const name of Object.keys(rules)) {
      touched.add(name);
      const msg = rules[name](form.elements[name].value, form);
      setFieldError(form, name, msg);
      if (msg) ok = false;
    }
    return ok;
  };
}

// Shared rules, matching the server's rules in lib/validate.js
const rules = {
  required: (label) => (v) => (v.trim() ? '' : `${label} is required.`),
  email: (v) => {
    v = v.trim();
    if (!v) return 'Email is required.';
    return EMAIL_RE.test(v) ? '' : 'Please enter a valid email address.';
  },
  maxLen: (label, n, required = true) => (v) => {
    v = v.trim();
    if (required && !v) return `${label} is required.`;
    return v.length > n ? `${label} must be ${n} characters or fewer.` : '';
  },
  futureDate: (v) => {
    if (!v) return 'Please choose a date and time.';
    const t = new Date(v).getTime();
    if (isNaN(t)) return 'Please choose a valid date and time.';
    return t > Date.now() ? '' : 'The event must be in the future.';
  },
  capacity: (min = 1) => (v) => {
    v = String(v).trim();
    if (!/^\d+$/.test(v) || Number(v) < 1) return 'Capacity must be a whole number of at least 1.';
    if (Number(v) > 10000) return 'Capacity must be 10,000 or fewer.';
    if (Number(v) < min) return `Capacity can't be lower than the ${min} people who already RSVPed.`;
    return '';
  },
};

// For pages that need a login. Sends visitors to the login page if needed.
async function requireUser() {
  const { ok, data } = await api('/api/me');
  if (!ok) {
    location.href = '/login.html?next=' + encodeURIComponent(location.pathname + location.search);
    return null;
  }
  const who = document.getElementById('who');
  if (who) who.textContent = data.user.name;
  const logoutBtn = document.getElementById('logout');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', async () => {
      await api('/api/logout', { method: 'POST' });
      location.href = '/';
    });
  }
  return data.user;
}

// Renders the big "seats left" counter used on the public and owner pages.
function renderSeats(container, seatsLeft, capacity) {
  container.replaceChildren();
  container.classList.toggle('full', seatsLeft === 0);
  container.classList.toggle('low', seatsLeft > 0 && seatsLeft <= Math.max(3, Math.ceil(capacity * 0.1)));
  const taken = capacity - seatsLeft;
  const pct = capacity ? Math.round((taken / capacity) * 100) : 0;
  const bar = el('span');
  bar.style.width = pct + '%';
  container.append(
    el('div', { className: 'seats-num' }, seatsLeft),
    el('div', { style: 'flex:1' },
      el('div', { className: 'seats-label' },
        seatsLeft === 0 ? 'No seats left — this event is full' : `seat${seatsLeft === 1 ? '' : 's'} left of ${capacity}`),
      el('div', { className: 'meter' }, bar)
    )
  );
}
