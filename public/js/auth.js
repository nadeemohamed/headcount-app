// auth.js — the login and registration forms.

// Only allow redirecting back to a page on THIS site (not to another website).
function nextUrl() {
  const next = new URLSearchParams(location.search).get('next');
  return next && next.startsWith('/') && !next.startsWith('//') ? next : '/dashboard.html';
}

const registerForm = document.getElementById('register-form');
if (registerForm) {
  const validateAll = liveValidate(registerForm, {
    name: rules.maxLen('Name', 80),
    email: rules.email,
    password: (v) => (v.length < 8 ? 'Password must be at least 8 characters.' : v.length > 72 ? 'Password must be 72 characters or fewer.' : ''),
    confirm: (v, form) => (v !== form.elements.password.value ? "Passwords don't match." : ''),
  });

  registerForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearErrors(registerForm);
    if (!validateAll()) return;

    const button = registerForm.querySelector('button[type=submit]');
    button.disabled = true;
    const f = registerForm.elements;
    const { ok, data } = await api('/api/register', {
      method: 'POST',
      body: { name: f.name.value, email: f.email.value, password: f.password.value },
    });
    button.disabled = false;
    if (ok) location.href = nextUrl();
    else showServerErrors(registerForm, data);
  });
}

const loginForm = document.getElementById('login-form');
if (loginForm) {
  const validateAll = liveValidate(loginForm, {
    email: rules.email,
    password: (v) => (v ? '' : 'Password is required.'),
  });

  loginForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearErrors(loginForm);
    if (!validateAll()) return;

    const button = loginForm.querySelector('button[type=submit]');
    button.disabled = true;
    const f = loginForm.elements;
    const { ok, data } = await api('/api/login', {
      method: 'POST',
      body: { email: f.email.value, password: f.password.value },
    });
    button.disabled = false;
    if (ok) location.href = nextUrl();
    else showServerErrors(loginForm, data);
  });
}
