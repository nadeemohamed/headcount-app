// dashboard.js — the page only logged-in organizers can see.
// requireUser() (in common.js) asks the server who is logged in.
// If nobody is, it sends the visitor to the login page.

requireUser().then((user) => {
  if (!user) return;
  document.getElementById('welcome').textContent = `Welcome, ${user.name}`;
});
