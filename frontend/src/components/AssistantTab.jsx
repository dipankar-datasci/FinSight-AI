import React, { useEffect, useMemo, useRef, useState } from "react";
import { runQuery } from "../api";
import { formatExactValue, formatLatency, formatMetricLabel, formatValue, statusBadgeMeta } from "../format";
import { EvidenceDrawer } from "./EvidenceDrawer";

const MODES = [
  { id: "agentic", label: "AI Research Synthesis (Full Verification)", hint: "Audited XBRL calculations, filing retrieval, and verbatim citation verification" },
  { id: "reranked", label: "Filing Search (Relevance Ranked)", hint: "Combined semantic and keyword search with relevance ranking" },
  { id: "hybrid", label: "Filing Search (Semantic + Keyword)", hint: "Combined vector and keyword passage search" },
  { id: "dense", label: "Filing Search (Semantic Concept)", hint: "Conceptual similarity search across filing passages" },
  { id: "sparse", label: "Filing Search (Exact Keyword)", hint: "Exact keyword matching across indexed filings" },
];

function buildExecutiveSummary(res) {
  if (!res) return "";
  if (res.status === "clarification_needed") {
    return res.missing?.[0] || "Additional clarification on company, period, or metric is required for accuracy.";
  }
  if (res.status === "unsupported") {
    return res.missing?.[0] || "This request falls outside the supported historical SEC Form 10-K research coverage.";
  }
  if (res.status === "insufficient_evidence") {
    return res.missing?.[0] || "Insufficient verified evidence was found in the selected filings.";
  }

  const parts = [];
  const okRows = (res.table || []).filter((r) => r.status === "ok");
  if (okRows.length > 0) {
    const sample = okRows
      .slice(0, 4)
      .map((r) => `${r.ticker} FY${r.fiscal_year} ${formatMetricLabel(r.metric)}: ${formatValue(r.value, r.unit)}`)
      .join(" · ");
    parts.push(`Verified ${okRows.length} financial line item${okRows.length === 1 ? "" : "s"} from SEC XBRL statements (${sample}${okRows.length > 4 ? ", …" : ""}).`);
  }
  if (res.claims?.length > 0) {
    parts.push(`Supported qualitative findings with ${res.claims.length} verbatim Form 10-K excerpt${res.claims.length === 1 ? "" : "s"} across ${(res.scope?.tickers || []).join(", ")}.`);
  }
  if (res.risk_comparison?.length > 0) {
    parts.push(`Completed year-over-year risk disclosure comparison (${(res.scope?.fiscal_years || []).map((y) => `FY${y}`).join(" vs ")}).`);
  }
  return parts.join(" ");
}

export default function AssistantTab({
  universe,
  question,
  setQuestion,
  tickers,
  setTickers,
  years,
  setYears,
  mode,
  setMode,
  history,
  setHistory,
  activeIdx,
  setActiveIdx,
  pendingPrompt,
  onClearPendingPrompt,
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [highlightEvId, setHighlightEvId] = useState(null);
  const [showCalcs, setShowCalcs] = useState(true);
  const [showAudit, setShowAudit] = useState(false);
  const [showTraceJson, setShowTraceJson] = useState(false);
  const lastNonceRef = useRef(null);

  const companies = universe?.companies || [];
  const allTickers = useMemo(() => companies.map((c) => c.ticker), [companies]);
  const allYears = useMemo(
    () => Array.from(new Set(companies.flatMap((c) => c.years.map((y) => y.year)))).sort(),
    [companies]
  );

  const submitQuestion = async (override = null) => {
    const qText = (override?.question ?? question).trim();
    const qTickers = override?.tickers ?? tickers;
    const qYears = override?.years ?? years;
    if (!qText) {
      setError("Enter a financial research question to analyze.");
      return;
    }
    setLoading(true);
    setError("");
    setHighlightEvId(null);
    try {
      const result = await runQuery({
        question: qText,
        tickers: qTickers,
        fiscal_years: qYears,
        mode,
      });
      const entry = {
        id: result.request_id || `${Date.now()}`,
        question: qText,
        requestedTickers: qTickers,
        requestedYears: qYears,
        mode,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        result,
      };
      setHistory((prev) => [entry, ...prev].slice(0, 20));
      setActiveIdx(0);
    } catch (err) {
      setError(err.message || "Query execution failed.");
    } finally {
      setLoading(false);
      if (pendingPrompt) onClearPendingPrompt?.();
    }
  };

  useEffect(() => {
    if (pendingPrompt && pendingPrompt.nonce !== lastNonceRef.current) {
      lastNonceRef.current = pendingPrompt.nonce;
      submitQuestion(pendingPrompt);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingPrompt]);

  const toggleTicker = (t) => {
    setTickers((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));
  };

  const toggleYear = (y) => {
    setYears((prev) => (prev.includes(y) ? prev.filter((x) => x !== y) : [...prev, y].sort()));
  };

  const onFormSubmit = (e) => {
    e.preventDefault();
    submitQuestion();
  };

  const activeEntry = history[activeIdx] || null;
  const res = activeEntry?.result || null;
  const badge = res ? statusBadgeMeta(res.status) : null;
  const execSummary = buildExecutiveSummary(res);

  const executedNodes = (res?.trace || []).map((t) => t.node).filter(Boolean);
  const routeTrace = (res?.trace || []).find((t) => t.node === "plan");

  return (
    <div className="assistant-layout">
      <aside className="assistant-sidebar">
        <section className="panel">
          <div className="panel-head">
            <h3>Filters &amp; Scope</h3>
            <div className="mini-actions">
              <button type="button" className="text-btn" onClick={() => setTickers(allTickers)}>All</button>
              <button type="button" className="text-btn" onClick={() => setTickers([])}>Auto</button>
            </div>
          </div>

          <div className="field-block">
            <span className="field-label">Companies ({tickers.length || "Auto"})</span>
            <div className="chip-wrap">
              {companies.map((c) => {
                const active = tickers.includes(c.ticker);
                return (
                  <button
                    key={c.ticker}
                    type="button"
                    className={`scope-chip ${active ? "scope-chip-active" : ""}`}
                    onClick={() => toggleTicker(c.ticker)}
                    title={c.name}
                  >
                    {c.ticker}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="field-block">
            <span className="field-label">Fiscal Years ({years.length || "Auto"})</span>
            <div className="chip-wrap">
              {allYears.map((yr) => {
                const active = years.includes(yr);
                return (
                  <button
                    key={yr}
                    type="button"
                    className={`scope-chip ${active ? "scope-chip-active" : ""}`}
                    onClick={() => toggleYear(yr)}
                  >
                    FY{yr}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="field-block">
            <label htmlFor="mode-select" className="field-label">Search Mode</label>
            <select id="mode-select" className="select-input" value={mode} onChange={(e) => setMode(e.target.value)}>
              {MODES.map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </select>
            <span className="field-hint">{MODES.find((m) => m.id === mode)?.hint}</span>
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <h3>Search History ({history.length})</h3>
            {history.length > 0 && (
              <button
                type="button"
                className="text-btn"
                onClick={() => {
                  setHistory([]);
                  setActiveIdx(0);
                }}
              >
                Clear
              </button>
            )}
          </div>
          {history.length === 0 ? (
            <p className="muted-empty">Your recent research queries and findings appear here during this session.</p>
          ) : (
            <div className="history-list">
              {history.map((item, idx) => {
                const meta = statusBadgeMeta(item.result?.status);
                return (
                  <button
                    key={item.id}
                    type="button"
                    className={`history-item ${idx === activeIdx ? "history-item-active" : ""}`}
                    onClick={() => setActiveIdx(idx)}
                  >
                    <div className="history-top">
                      <span className={`badge badge-${meta.tone}`}>{meta.label}</span>
                      <span className="history-time">{item.timestamp}</span>
                    </div>
                    <div className="history-q">{item.question}</div>
                  </button>
                );
              })}
            </div>
          )}
        </section>
      </aside>

      <div className="assistant-main stack-md">
        <section className="panel">
          <form onSubmit={onFormSubmit} className="query-form">
            <label htmlFor="question-box" className="field-label">
              Ask a Financial or Form 10-K Disclosure Question
            </label>
            <textarea
              id="question-box"
              rows={3}
              className="textarea-input"
              placeholder="Ask for company financials, margin comparisons, Item 1A risk factors, or multi-year filing changes..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={loading}
            />
            <div className="query-bar-actions">
              <span className="scope-summary">
                Scope: <strong>{tickers.length ? tickers.join(", ") : "Auto-detect"}</strong> ·{" "}
                <strong>{years.length ? years.map((y) => `FY${y}`).join(", ") : "Auto-detect"}</strong>
              </span>
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? "Analyzing SEC Filings..." : "Run Research Query"}
              </button>
            </div>
          </form>
          {error && <div className="alert alert-danger">{error}</div>}
        </section>

        {loading && (
          <section className="panel loading-panel">
            <div className="spinner" aria-hidden="true" />
            <div>
              <strong>Searching SEC Form 10-K &amp; XBRL Filings</strong>
              <p className="muted-copy">Validating company metrics, ranking relevant filing sections, and verifying source citations.</p>
            </div>
          </section>
        )}

        {!loading && !res && (
          <section className="panel empty-workspace">
            <h3>AI Financial Research</h3>
            <p>
              Filter companies and fiscal years on the left or specify them in your query.
              All figures are sourced directly from SEC XBRL statements and linked to exact filing coordinates.
            </p>
          </section>
        )}

        {!loading && res && (
          <>
            <section className="panel report-header-panel">
              <div className="result-header">
                <div className="result-title-row">
                  <div className="inline-pills">
                    <span className={`badge badge-${badge.tone}`}>{badge.label}</span>
                    {res.scope?.tickers?.length > 0 && (
                      <span className="pill">{res.scope.tickers.join(", ")}</span>
                    )}
                    {res.scope?.fiscal_years?.length > 0 && (
                      <span className="pill">{res.scope.fiscal_years.map((y) => `FY${y}`).join(", ")}</span>
                    )}
                    {res.intent && <span className="pill pill-blue">{res.intent.replace("_", " ")}</span>}
                  </div>
                  <h3 className="result-q">{activeEntry.question}</h3>
                </div>
                <div className="header-right-meta">
                  <div className="latency-chip">
                    <span>Response Time</span>
                    <strong>{formatLatency(res.duration_ms)}</strong>
                  </div>
                  <button type="button" className="text-btn" onClick={() => setShowAudit((v) => !v)}>
                    {showAudit ? "Hide technical lineage" : "Technical lineage"}
                  </button>
                </div>
              </div>

              {execSummary && (
                <div className="exec-summary-box">
                  <span className="exec-summary-label">Key Findings</span>
                  <p>{execSummary}</p>
                </div>
              )}

              {showAudit && (
                <div className="audit-drawer">
                  <div className="transparency-strip">
                    <div className="tp-item">
                      <span>Query Category</span>
                      <strong>{res.intent || "stopped"}</strong>
                    </div>
                    <div className="tp-item">
                      <span>Routing Mode</span>
                      <strong>{res.query_router || "semantic"}</strong>
                    </div>
                    <div className="tp-item">
                      <span>Model &amp; Ranker</span>
                      <strong>{res.model_backend} / {res.reranker}</strong>
                    </div>
                    <div className="tp-item">
                      <span>Passages Reviewed</span>
                      <strong>{res.retrieved?.length ?? 0}</strong>
                    </div>
                    <div className="tp-item">
                      <span>Cited Sources</span>
                      <strong>{res.citations?.length ?? 0}</strong>
                    </div>
                  </div>

                  {routeTrace?.metrics?.length > 0 && (
                    <div className="mapped-metrics-row">
                      <span className="tp-label">Resolved Metrics:</span>
                      {routeTrace.metrics.map((m) => (
                        <span key={m} className="pill pill-blue">{formatMetricLabel(m)}</span>
                      ))}
                    </div>
                  )}

                  {executedNodes.length > 0 && (
                    <div className="workflow-strip">
                      <span className="tp-label">Execution Stages:</span>
                      <div className="workflow-nodes">
                        {executedNodes.map((n, idx) => (
                          <React.Fragment key={`${n}-${idx}`}>
                            {idx > 0 && <span className="flow-arrow">→</span>}
                            <span className="node-pill">{n}</span>
                          </React.Fragment>
                        ))}
                      </div>
                      <button type="button" className="text-btn" onClick={() => setShowTraceJson((v) => !v)}>
                        {showTraceJson ? "Hide raw JSON" : "Raw trace JSON"}
                      </button>
                    </div>
                  )}

                  {showTraceJson && (
                    <pre className="trace-pre">{JSON.stringify(res.trace, null, 2)}</pre>
                  )}
                </div>
              )}
            </section>

            {res.missing?.length > 0 && (
              <section className={`alert ${res.status === "clarification_needed" ? "alert-info" : "alert-warning"}`}>
                <strong>
                  {res.status === "clarification_needed"
                    ? "Clarification Needed"
                    : res.status === "unsupported"
                    ? "Scope Limitation"
                    : "Coverage Notice"}
                </strong>
                <ul>
                  {res.missing.map((msg, idx) => (
                    <li key={idx}>{msg}</li>
                  ))}
                </ul>
              </section>
            )}

            {res.table?.length > 0 && (
              <section className="panel">
                <div className="panel-head">
                  <h3>Financial Statements &amp; Ratios</h3>
                  <span className="muted-count">{res.table.length} line item{res.table.length === 1 ? "" : "s"}</span>
                </div>
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Company</th>
                        <th>Fiscal Year</th>
                        <th>Line Item</th>
                        <th className="num">Reported Value</th>
                        <th>Period End</th>
                        <th>XBRL Concept</th>
                      </tr>
                    </thead>
                    <tbody>
                      {res.table.map((row, idx) => {
                        const firstEv = (res.citations || []).find((c) => (row.evidence_ids || []).includes(c.id));
                        const xbrlTag =
                          row.tag ||
                          (firstEv?.locator && firstEv.locator.includes(":") ? firstEv.locator.split(";")[0].trim() : null) ||
                          (row.calculation_id ? "Calculated Ratio" : "XBRL Verified");
                        return (
                          <tr key={`${row.ticker}-${row.fiscal_year}-${row.metric}-${idx}`}>
                            <td><span className="pill pill-dark">{row.ticker}</span></td>
                            <td>FY{row.fiscal_year}</td>
                            <td>{formatMetricLabel(row.metric)}</td>
                            <td className="num mono" title={formatExactValue(row.value, row.unit)}>
                              <strong>{row.status === "ok" ? formatValue(row.value, row.unit) : "Unavailable"}</strong>
                            </td>
                            <td className="mono">{row.period_end || "—"}</td>
                            <td>
                              {row.status === "ok" ? (
                                <span className="pill pill-success mono">{xbrlTag}</span>
                              ) : (
                                <span className="pill pill-warn">{row.reason || "unavailable"}</span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </section>
            )}

            {res.calculations?.length > 0 && (
              <section className="panel">
                <div className="panel-head">
                  <h3>Ratio Calculations ({res.calculations.length})</h3>
                  <button type="button" className="text-btn" onClick={() => setShowCalcs((v) => !v)}>
                    {showCalcs ? "Collapse" : "Expand"}
                  </button>
                </div>
                {showCalcs && (
                  <div className="calc-list">
                    {res.calculations.map((c) => (
                      <div key={c.id} className="calc-card">
                        <div className="calc-top">
                          <strong>{c.ticker} FY{c.fiscal_year} · {formatMetricLabel(c.metric)}</strong>
                          <span className="mono calc-val">{formatValue(c.value, c.unit)}</span>
                        </div>
                        <div className="calc-formula mono">{c.formula}</div>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            )}

            {res.risk_comparison?.length > 0 && (
              <section className="panel">
                <div className="panel-head">
                  <h3>Year-over-Year Risk Comparison</h3>
                  <span className="muted-count">{res.risk_comparison.length} company comparison</span>
                </div>
                <div className="stack-md">
                  {res.risk_comparison.map((rc) => (
                    <div key={rc.ticker} className="risk-compare-card">
                      <div className="risk-compare-head">
                        <span className="pill pill-dark">{rc.ticker}</span>
                        <strong>{rc.assessment}</strong>
                      </div>
                      <div className="two-col">
                        <div className="quote-box">
                          <div className="quote-meta">Earlier · FY{rc.earlier?.fiscal_year}</div>
                          <blockquote>“{rc.earlier?.text}”</blockquote>
                        </div>
                        <div className="quote-box">
                          <div className="quote-meta">Later · FY{rc.later?.fiscal_year}</div>
                          <blockquote>“{rc.later?.text}”</blockquote>
                        </div>
                      </div>
                      <p className="muted-copy">{rc.qualification}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {res.claims?.length > 0 && (
              <section className="panel">
                <div className="panel-head">
                  <h3>Filing Excerpts</h3>
                  <span className="muted-count">{res.claims.length} verified excerpt{res.claims.length === 1 ? "" : "s"}</span>
                </div>
                <div className="claims-list">
                  {res.claims.map((claim, idx) => {
                    const cited = (res.citations || []).find((c) => (claim.evidence_ids || []).includes(c.id));
                    return (
                      <div key={`${claim.ticker}-${claim.fiscal_year}-${idx}`} className="claim-item">
                        <div className="claim-meta">
                          <span className="pill pill-dark">{claim.ticker}</span>
                          <span className="pill">FY{claim.fiscal_year}</span>
                          {cited?.section && <span className="pill pill-soft">Item {cited.section.toUpperCase()}</span>}
                          {cited?.locator && <span className="claim-locator">{cited.locator}</span>}
                          {(claim.evidence_ids || []).map((evId) => (
                            <button
                              key={evId}
                              type="button"
                              className="text-btn mono"
                              onClick={() => {
                                setHighlightEvId(evId);
                                document.getElementById(`ev-${evId}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
                              }}
                            >
                              Locate Source ↓
                            </button>
                          ))}
                        </div>
                        <blockquote>“{claim.text}”</blockquote>
                      </div>
                    );
                  })}
                </div>
              </section>
            )}

            <EvidenceDrawer citations={res.citations || []} claims={res.claims || []} highlightId={highlightEvId} />

            {res.limitations?.length > 0 && (
              <footer className="limitations-bar">
                <strong>Compliance Notice:</strong> {res.limitations.join(" ")}
              </footer>
            )}
          </>
        )}
      </div>
    </div>
  );
}
