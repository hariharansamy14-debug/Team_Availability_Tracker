const list = document.getElementById('members');
const countEl = document.getElementById('count');
const errorEl = document.getElementById('error');
const members = new Map(); // id -> last state confirmed by the server
const form = document.getElementById('form');
const search = document.getElementById('search');
const filter = document.getElementById('filter');
const deleted = new Set();
let editing = null;
let retryTimer;

async function api(url, options = {}) {
  const res = await fetch(url, { ...options, cache: 'no-store', signal: AbortSignal.timeout(8000) });
  if (!res.ok) throw new Error(`Server returned ${res.status}`);
  return res.status === 204 ? null : res.json();
}

function showError(message) {
  errorEl.textContent = message;
  errorEl.hidden = !message;
}

// Cards and count are both drawn from the same confirmed data.
function render(m) {
  m.card.classList.toggle('available', m.available);
  for (const key of ['name', 'role', 'email', 'phone', 'note']) {
    const el = m.card.querySelector(`.${key}`);
    el.textContent = m[key];
    el.hidden = !m[key];
  }
  m.card.querySelector('.state').textContent = m.available ? 'Available' : 'Not available';
  m.input.checked = m.available;
  m.input.setAttribute('aria-label', `${m.name} is available`);
  refresh();
}

function refresh() {
  const all = [...members.values()];
  const text = search.value.trim().toLowerCase();
  let shown = 0;
  for (const m of all) {
    const match = `${m.name} ${m.role}`.toLowerCase().includes(text)
      && (filter.value === 'all' || m.available === (filter.value === 'yes'));
    m.card.hidden = !match;
    if (match) shown++;
  }
  countEl.textContent = `${all.filter(m => m.available).length} of ${all.length} available`;
  document.getElementById('shown').textContent = shown === all.length ? '' : `Showing ${shown} of ${all.length} members`;
}

function addCard(data) {
  const card = document.createElement('li');
  card.className = 'card';
  card.innerHTML = '<div><h2 class="name"></h2><p class="role"></p><p class="state"></p><p class="note"></p><p class="email"></p><p class="phone"></p><button type="button" class="edit">Edit</button> <button type="button" class="remove">Remove</button></div><input type="checkbox" class="switch" role="switch" autocomplete="off">';
  const input = card.querySelector('.switch');
  const m = { ...data, card, input, pending: false, version: 0 };
  input.addEventListener('change', () => save(m, input.checked));
  card.querySelector('.edit').addEventListener('click', () => openForm(m));
  card.querySelector('.remove').addEventListener('click', () => remove(m));
  members.set(data.id, m);
  list.append(card);
  render(m);
}

function drop(m) {
  m.card.remove();
  members.delete(m.id);
  deleted.add(m.id);
  refresh();
}

function openForm(m) {
  editing = m;
  form.reset();
  if (m) for (const key of ['name', 'role', 'email', 'phone', 'note']) form.elements[key].value = m[key];
  form.hidden = false;
  form.scrollIntoView({ block: 'nearest' });
  form.elements.name.focus();
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  const button = document.getElementById('save');
  const target = editing;
  button.disabled = true;
  if (target) target.version++;
  showError('');
  try {
    const saved = await api(target ? `/members/${target.id}` : '/members', {
      method: target ? 'PATCH' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(Object.fromEntries(new FormData(form))),
    });
    deleted.delete(saved.id);
    const m = members.get(saved.id);
    if (m) {
      Object.assign(m, saved);
      m.version++;
      render(m);
    } else addCard(saved);
    if (editing === target) form.hidden = true;
  } catch {
    showError('Could not save the details. Check the list before trying again.');
    setTimeout(sync, 0);
  } finally {
    button.disabled = false;
  }
});

async function remove(m) {
  if (!confirm(`Remove ${m.name} from the team?`)) return;
  m.version++;
  showError('');
  try {
    await api(`/members/${m.id}`, { method: 'DELETE' });
    drop(m);
    if (editing === m) form.hidden = true;
  } catch {
    showError(`Could not remove ${m.name}. Please try again.`);
    setTimeout(sync, 0);
  }
}

document.getElementById('add').addEventListener('click', () => openForm(null));
document.getElementById('cancel').addEventListener('click', () => { form.hidden = true; });
search.addEventListener('input', refresh);
filter.addEventListener('change', refresh);

async function save(m, wanted) {
  m.pending = true;
  m.version++;
  m.input.disabled = true;
  showError('');
  try {
    const saved = await api(`/members/${m.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ available: wanted }),
    });
    m.available = saved.available;
  } catch {
    showError(`Could not save the change for ${m.name}. The toggle was switched back. Please try again.`);
    // The server may have saved before the reply was lost, so ask what it holds.
    setTimeout(sync, 0);
  } finally {
    m.pending = false;
    m.version++;
    m.input.disabled = false;
    render(m);
  }
}

async function sync() {
  clearTimeout(retryTimer);
  const before = new Map([...members].map(([id, m]) => [id, m.version]));
  try {
    const rows = await api('/members');
    const ids = new Set(rows.map(r => r.id));
    for (const [id, m] of members) {
      if (!ids.has(id) && !m.pending && m.version === before.get(id)) drop(m);
    }
    for (const data of rows) {
      const m = members.get(data.id);
      if (!m) { if (!deleted.has(data.id)) addCard(data); }
      // Skip cards that changed while this request was in flight.
      else if (!m.pending && m.version === before.get(data.id)) {
        Object.assign(m, data);
        render(m);
      }
    }
    if (errorEl.dataset.offline) { showError(''); delete errorEl.dataset.offline; }
  } catch {
    errorEl.dataset.offline = '1';
    showError('Cannot reach the server, so the states shown may be out of date. Retrying…');
    retryTimer = setTimeout(sync, 3000);
  }
}

refresh();
countEl.textContent = 'Loading team…';
sync();
window.addEventListener('pageshow', e => { if (e.persisted) sync(); });
