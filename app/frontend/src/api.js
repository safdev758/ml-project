import { notifications } from '@mantine/notifications';

async function call(method, url, body) {
  const res = await fetch(url, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let msg = `${res.status}`;
    try {
      const j = await res.json();
      msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail);
    } catch { /* not JSON */ }
    notifications.show({ color: 'poppy', title: 'Not saved', message: msg });
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  get: (u) => call('GET', u),
  post: (u, b) => call('POST', u, b ?? {}),
  patch: (u, b) => call('PATCH', u, b),
  del: (u) => call('DELETE', u),
};

export const DRUGS = ['metformin', 'sglt2', 'glp1', 'dpp4', 'sulfonylurea', 'tzd', 'insulin'];
export const DRUG_NAMES = {
  metformin: 'Metformin', sglt2: 'SGLT2 inhibitor', glp1: 'GLP-1 agonist', dpp4: 'DPP-4 inhibitor',
  sulfonylurea: 'Sulfonylurea', tzd: 'Thiazolidinedione', insulin: 'Insulin',
};

export const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '');
export const fmtTime = (iso) => (iso ? new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '');
export const topSubtype = (probs) => (probs ? Object.entries(probs).sort((a, b) => b[1] - a[1])[0][0] : null);

export function storage(key, fallback) {
  try {
    const v = localStorage.getItem(key);
    return v ? JSON.parse(v) : fallback;
  } catch {
    return fallback;
  }
}
export function store(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch { /* storage unavailable */ }
}
