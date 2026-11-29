// Local Vite development uses a same-origin /api proxy. Set VITE_API_BASE_URL
// only when the frontend and backend are intentionally hosted separately.
const configuredApiBase = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");
export const API_BASE_URL = configuredApiBase.replace(/\/api$/i, "");
let csrfToken = "";
let accessToken = "";

export function clearAccessToken() { accessToken = ""; }

async function request(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const csrfCookie = typeof document !== "undefined" ? document.cookie.split("; ").find((item) => item.startsWith("resolveai_csrf="))?.split("=").slice(1).join("=") : "";
  const csrf = csrfToken || csrfCookie;
  const publicPath = new Set(["/api/health", "/api/auth/register", "/api/auth/login", "/api/auth/demo", "/api/auth/logout"]).has(path);
  const { headers: optionHeaders, ...requestOptions } = options;
  const headers = {
    ...(method !== "GET" ? { "Content-Type": "application/json" } : {}),
    ...(!publicPath && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    ...(method !== "GET" && csrf ? { "X-CSRF-Token": decodeURIComponent(csrf) } : {}),
    ...(optionHeaders || {}),
  };
  const response = await fetch(`${API_BASE_URL}${path}`, { ...requestOptions, headers, credentials: "include" });
  const payload = await response.json().catch(() => ({}));
  if (payload.csrf_token) csrfToken = payload.csrf_token;
  if (payload.access_token) accessToken = payload.access_token;
  if (path === "/api/auth/logout" && response.ok) { csrfToken = ""; accessToken = ""; }
  if (response.status === 401) {
    accessToken = "";
    if (!path.startsWith("/api/auth/")) globalThis.dispatchEvent(new CustomEvent("resolveai:unauthorized"));
  }
  if (!response.ok) {
    const error = new Error(payload.detail || "ResolveAI could not complete that request.");
    error.status = response.status;
    throw error;
  }
  return payload;
}

export const api = {
  authMe: () => request("/api/auth/me"),
  login: (body) => request("/api/auth/login", { method: "POST", body: JSON.stringify(body) }),
  register: (body) => request("/api/auth/register", { method: "POST", body: JSON.stringify(body) }),
  demoLogin: () => request("/api/auth/demo", { method: "POST", body: JSON.stringify({}) }),
  logout: () => request("/api/auth/logout", { method: "POST", body: JSON.stringify({}) }),
  adminUsers: () => request("/api/admin/users"),
  health: () => request("/api/health"),
  knowledgeStats: () => request("/api/knowledge-base/stats"),
  knowledgeDocuments: () => request("/api/knowledge-base/documents"),
  tickets: (filters = {}) => {
    const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value));
    return request(`/api/tickets?${query}`);
  },
  ticketStats: () => request("/api/tickets/stats"),
  ticket: (ticketId) => request(`/api/tickets/${encodeURIComponent(ticketId)}`),
  ticketHistory: (ticketId) => request(`/api/tickets/${encodeURIComponent(ticketId)}/history`),
  updateTicketStatus: (ticketId, status, note = "") => request(`/api/tickets/${encodeURIComponent(ticketId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, note: note || null }),
  }),
  agentChat: (body) => request("/api/agent/chat", { method: "POST", body: JSON.stringify(body) }),
  confirmProposal: (body) => request("/api/agent/confirm", { method: "POST", body: JSON.stringify(body) }),
};
