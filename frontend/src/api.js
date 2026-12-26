/**
 * Typed HTTP client helpers for the FinSight AI FastAPI backend.
 * Uses relative paths so Vite dev proxy and FastAPI static serving both work.
 */

async function requestJson(url, options = {}) {
  const response = await fetch(url, options);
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
    const detail = data?.detail || `Request failed (HTTP ${response.status})`;
    const error = new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    error.status = response.status;
    throw error;
  }
  return data;
}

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

export function getEvaluations(reportId = "") {
  const qs = reportId ? `?report_id=${encodeURIComponent(reportId)}` : "";
  return requestJson(`/api/v1/evaluations${qs}`);
}

export function getEvidenceContext(evidenceId) {
  return requestJson(`/api/v1/evidence/${encodeURIComponent(evidenceId)}`);
}
