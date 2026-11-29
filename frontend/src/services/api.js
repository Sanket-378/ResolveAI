export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "ResolveAI could not complete that request.");
  return payload;
}

export const api = {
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
