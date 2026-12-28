// All calls to the Django API go through here.
const BASE = "/api/v1";

function read(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}
function write(key, value) {
  try { value ? localStorage.setItem(key, value) : localStorage.removeItem(key); } catch { /* private mode */ }
}

export const tokens = {
  get access() { return read("hc_access"); },
  get refresh() { return read("hc_refresh"); },
  set(access, refresh) { write("hc_access", access); if (refresh) write("hc_refresh", refresh); },
  clear() { write("hc_access", null); write("hc_refresh", null); },
};

export class ApiError extends Error {
  constructor(status, data) {
    super(errorText(data) || `Request failed (${status})`);
    this.status = status;
    this.data = data;
  }
}

// Turn Django REST error shapes into one readable sentence.
export function errorText(data) {
  if (!data) return "";
  if (typeof data === "string") return data;
  if (Array.isArray(data)) return data.map(errorText).join(" ");
  if (data.detail) return errorText(data.detail);
  return Object.entries(data)
    .map(([field, msg]) => (field === "non_field_errors" ? "" : `${field.replace(/_/g, " ")}: `) + errorText(msg))
    .join(" ");
}

let refreshing = null;
async function refreshAccess() {
  if (!tokens.refresh) return false;
  refreshing ??= fetch(`${BASE}/auth/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: tokens.refresh }),
  })
    .then(async (r) => (r.ok ? (tokens.set((await r.json()).access), true) : false))
    .catch(() => false)
    .finally(() => { refreshing = null; });
  return refreshing;
}

async function request(path, { method = "GET", body, blob } = {}, retry = true) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (tokens.access) headers.Authorization = `Bearer ${tokens.access}`;
  const response = await fetch(`${BASE}${path}`, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 401 && retry && tokens.refresh && (await refreshAccess())) {
    return request(path, { method, body, blob }, false);
  }
  if (response.status === 401 && tokens.access) {
    tokens.clear();
    window.dispatchEvent(new Event("hc:logout"));
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiError(response.status, data);
  }
  if (blob) return response.blob();
  return response.status === 204 ? null : response.json();
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: "POST", body: body ?? {} }),
  patch: (path, body) => request(path, { method: "PATCH", body }),
  del: (path) => request(path, { method: "DELETE" }),
  blob: (path) => request(path, { blob: true }),
};

// Fetch a PDF with the login token and open it in a new tab.
export async function openPdf(path) {
  const tab = window.open("", "_blank"); // opened first so pop-up blockers allow it
  try {
    const url = URL.createObjectURL(await api.blob(path));
    if (tab) tab.location.href = url; else window.location.href = url;
  } catch (error) {
    tab?.close();
    throw error;
  }
}
