/**
 * Typed HTTP client helpers for the FinSight AI FastAPI backend.
 * Uses same-origin session cookies + in-memory CSRF tokens (never persisted to localStorage).
 */

let csrfToken = "";
let unauthorizedHandler = null;

export function setCsrfToken(token) {
  csrfToken = token || "";
}

export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = typeof fn === "function" ? fn : null;
}

async function requestJson(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { ...(options.headers || {}) };
  if (method !== "GET" && method !== "HEAD" && csrfToken) {
    headers["X-CSRF-Token"] = csrfToken;
  }
  const response = await fetch(url, {
    ...options,
    method,
    headers,
    credentials: "same-origin",
  });
  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (!response.ok) {
    if (response.status === 401 && !url.startsWith("/api/v1/auth/") && unauthorizedHandler) {
      unauthorizedHandler();
    }
    const detail = data?.detail || `Request failed (HTTP ${response.status})`;
    const error = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    error.status = response.status;
    throw error;
  }
  return data;
}

/* ---------- Authentication ---------- */

export function getAuthConfig() {
  return requestJson("/api/v1/auth/config");
}

export function getMe() {
  return requestJson("/api/v1/auth/me");
}

export function registerAccount(payload) {
  return requestJson("/api/v1/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function startGuestSession() {
  return requestJson("/api/v1/auth/guest", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: "{}",
  });
}

export function loginAccount(payload) {
  return requestJson("/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function logoutAccount() {
  return requestJson("/api/v1/auth/logout", {
    method: "POST",
  });
}

export function updateProfile(payload) {
  return requestJson("/api/v1/auth/profile", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

/* ---------- Core Corpus & Analytics ---------- */

export function getHealth() {
  return requestJson("/health");
}

export function getUniverse() {
  return requestJson("/api/v1/universe");
}

export function getAnalytics(tickers = [], metrics = []) {
  const params = new URLSearchParams();
  if (tickers.length > 0) params.set("tickers", tickers.join(","));
  if (metrics.length > 0) params.set("metrics", metrics.join(","));
  const qs = params.toString();
  return requestJson(`/api/v1/analytics${qs ? `?${qs}` : ""}`);
}

export function runQuery(payload) {
  return requestJson("/api/v1/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function runFilingQuery(payload) {
  return requestJson("/api/v1/filings/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getEvaluations(reportId = "") {
  const qs = reportId ? `?report_id=${encodeURIComponent(reportId)}` : "";
  return requestJson(`/api/v1/evaluations${qs}`);
}

export function getEvidenceContext(evidenceId) {
  return requestJson(`/api/v1/evidence/${encodeURIComponent(evidenceId)}`);
}

/* ---------- Conversational Copilot ---------- */

export function listConversations() {
  return requestJson("/api/v1/conversations");
}

export function createConversation(payload) {
  return requestJson("/api/v1/conversations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getConversation(id) {
  return requestJson(`/api/v1/conversations/${encodeURIComponent(id)}`);
}

export function updateConversation(id, payload) {
  return requestJson(`/api/v1/conversations/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function deleteConversation(id) {
  return requestJson(`/api/v1/conversations/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export function sendConversationMessage(conversationId, payload) {
  return requestJson(`/api/v1/conversations/${encodeURIComponent(conversationId)}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

/* ---------- Watchlists ---------- */

export function getWatchlists() {
  return requestJson("/api/v1/watchlists");
}

export function createWatchlist(payload) {
  return requestJson("/api/v1/watchlists", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function deleteWatchlist(id) {
  return requestJson(`/api/v1/watchlists/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

/* ---------- Research Memos ---------- */

export function listMemos() {
  return requestJson("/api/v1/memos");
}

export function createMemo(payload) {
  return requestJson("/api/v1/memos", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getMemo(id) {
  return requestJson(`/api/v1/memos/${encodeURIComponent(id)}`);
}

export function updateMemo(id, payload) {
  return requestJson(`/api/v1/memos/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function attachMemoItem(memoId, payload) {
  return requestJson(`/api/v1/memos/${encodeURIComponent(memoId)}/items`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function deleteMemoItem(memoId, itemId) {
  return requestJson(`/api/v1/memos/${encodeURIComponent(memoId)}/items/${encodeURIComponent(itemId)}`, {
    method: "DELETE",
  });
}

export function deleteMemo(id) {
  return requestJson(`/api/v1/memos/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

export function memoMarkdownUrl(id) {
  return `/api/v1/memos/${encodeURIComponent(id)}/export.md`;
}

/* ---------- Risk Screening ---------- */

export function getScreeningRules() {
  return requestJson("/api/v1/screening/rules");
}

export function runNumericScreening(payload) {
  return requestJson("/api/v1/screening/numeric", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function runDisclosureScreening(payload) {
  return requestJson("/api/v1/screening/disclosure", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
