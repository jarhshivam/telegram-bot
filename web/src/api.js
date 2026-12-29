const DEFAULT_BASE = import.meta.env.VITE_API_BASE || "";

export function getApiBase() {
  return localStorage.getItem("ud_api_base") || DEFAULT_BASE;
}

export function getToken() {
  return localStorage.getItem("ud_token") || "";
}

export function setToken(t) {
  if (t) localStorage.setItem("ud_token", t);
  else localStorage.removeItem("ud_token");
}

export async function apiFetch(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${getApiBase()}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {}
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return res;
}

export function downloadUrlForJob(jobId) {
  return `${getApiBase()}/api/downloads/file/${jobId}`;
}

export function qrUrlForJob(jobId) {
  return `${getApiBase()}/api/downloads/qr/${jobId}`;
}
