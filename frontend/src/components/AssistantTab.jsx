import { datasetLabel, datasetNotice } from "../provenance";
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  BookmarkPlus,
  Bot,
  ChevronDown,
  ChevronUp,
  Lock,
  MessageSquare,
  Pencil,
  Plus,
  SendHorizontal,
  SlidersHorizontal,
  Trash2,
  User,
  X,
} from "lucide-react";
import {
  attachMemoItem,
  createConversation,
  deleteConversation,
  getConversation,
  listConversations,
  listMemos,
  sendConversationMessage,
  updateConversation,
} from "../api";
import { formatExactValue, formatLatency, formatMetricLabel, formatValue, statusBadgeMeta } from "../format";
import { EvidenceDrawer } from "./EvidenceDrawer";

const MODES = [
  { id: "agentic", label: "AI Synthesis (Full Verification)" },
  { id: "reranked", label: "Filing Search (Relevance Ranked)" },
  { id: "hybrid", label: "Filing Search (Semantic + Keyword)" },
  { id: "dense", label: "Filing Search (Semantic Concept)" },
  { id: "sparse", label: "Filing Search (Exact Keyword)" },
];

const FOLLOWUP_SUGGESTIONS = [
  "What about 2023?",
  "And net income?",
  "What supply chain risks were disclosed?",
];

function buildExecutiveSummary(res) {
  if (!res) return "";
  const kind = res.dataset_kind;
  if (res.status === "clarification_needed") {
    return res.missing?.[0] || "Additional clarification on company, period, or metric is required for accuracy.";
  }
  if (res.status === "unsupported") {
    return res.missing?.[0] || "This request falls outside the supported snapshot coverage.";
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
    parts.push(
      `Computed ${okRows.length} financial line item${okRows.length === 1 ? "" : "s"} from ${kind === "sec" ? "SEC XBRL data" : kind === "synthetic" ? "fictional demo data" : "snapshot records"} (${sample}${okRows.length > 4 ? ", …" : ""
      }).`
    );
  }
  if (res.claims?.length > 0) {
    parts.push(
      `Grounded qualitative findings with ${res.claims.length} verbatim ${kind === "sec" ? "Form 10-K" : kind === "synthetic" ? "fictional report" : "source"} excerpt${res.claims.length === 1 ? "" : "s"
      } across ${(res.scope?.tickers || []).join(", ")}.`
    );
  }
  if (res.risk_comparison?.length > 0) {
    parts.push(
      `Completed disclosure excerpt comparison (${(res.scope?.fiscal_years || []).map((y) => `FY${y}`).join(" vs ")}).`
    );
  }
  return parts.join(" ");
}

function AssistantTurnCard({ turn, isLatest, onCreateMemoFromResult }) {
  const res = turn.payload || {};
  const isSec = res.dataset_kind === "sec";
  const badge = statusBadgeMeta(res.status || turn.status);
  const execSummary = buildExecutiveSummary(res);
  const [highlightEvId, setHighlightEvId] = useState(null);
  const [showCalcs, setShowCalcs] = useState(false);
  const [showSources, setShowSources] = useState(Boolean(isLatest && res.citations?.length));
  const [showAudit, setShowAudit] = useState(false);
  const [showTraceJson, setShowTraceJson] = useState(false);
  const [memoPickerOpen, setMemoPickerOpen] = useState(false);
  const [savedMemos, setSavedMemos] = useState([]);
  const [memoMsg, setMemoMsg] = useState("");

  const executedNodes = (res?.trace || []).map((t) => t.node).filter(Boolean);
  const routeTrace = (res?.trace || []).find((t) => t.node === "plan");

  const openSaveToMemo = async () => {
    setMemoMsg("");
    setMemoPickerOpen((o) => !o);
    try {
      const mres = await listMemos();
      setSavedMemos(mres.memos || []);
    } catch {
      setSavedMemos([]);
    }
  };

  const attachToExistingMemo = async (memoId) => {
    if (!res?.request_id) return;
    setMemoMsg("");
    try {
      await attachMemoItem(memoId, { item_type: "query_result", source_request_id: res.request_id });
      setMemoMsg("Finding attached to research memo.");
      setMemoPickerOpen(false);
    } catch (err) {
      setMemoMsg(err.message || "Could not attach finding (check memo scope compatibility).");
    }
  };

  const jumpToCitation = (evId) => {
    setShowSources(true);
    setHighlightEvId(evId);
    setTimeout(() => {
      document.getElementById(`ev-${evId}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 60);
  };

  return (
    <div className="chat-bot-row">
      <div className="chat-bot-badge" aria-hidden="true">
        <Bot size={15} />
      </div>

      <div className="chat-bot-outer">
        <div className="chat-bot-inner">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            <div className="inline-pills">
              <span className={`badge badge-${badge.tone}`}>{badge.label}</span>
              {res.scope?.tickers?.length > 0 && <span className="pill pill-dark">{res.scope.tickers.join(", ")}</span>}
              {res.scope?.fiscal_years?.length > 0 && (
                <span className="pill">{res.scope.fiscal_years.map((y) => `FY${y}`).join(", ")}</span>
              )}
              {res.intent && <span className="pill pill-blue">{res.intent.replace("_", " ")}</span>}
              {turn.resolved_question && res.used_context && (
                <span className="pill pill-soft">Context: {turn.resolved_question}</span>
              )}
            </div>

            <div className="inline-pills">
              {res.duration_ms !== undefined && (
                <span className="muted-copy mono">{formatLatency(res.duration_ms)}</span>
              )}
              {res.request_id && res.scope?.tickers?.length > 0 && (
                <button type="button" className="locator-btn" onClick={openSaveToMemo}>
                  <BookmarkPlus size={12} />
                  Save to Memo
                </button>
              )}
            </div>
          </div>

          {res.dataset_kind !== "sec" && (
            <div className="alert alert-warning"><strong>{datasetLabel(res.dataset_kind)}.</strong> {datasetNotice(res.dataset_kind)}</div>
          )}
          <p>{isSec ? turn.content || execSummary : execSummary || "See snapshot coverage below."}</p>
          {isSec && execSummary && execSummary !== turn.content && (
            <p className="muted-copy">{execSummary}</p>
          )}

          {memoMsg && <div className="alert alert-info">{memoMsg}</div>}
          {memoPickerOpen && (
            <div className="audit-drawer">
              <div className="inline-pills" style={{ justifyContent: "space-between" }}>
                <strong style={{ fontSize: "12.5px" }}>Attach verified finding to Research Memo</strong>
                {onCreateMemoFromResult && (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => {
                      setMemoPickerOpen(false);
                      onCreateMemoFromResult(res, turn.resolved_question || turn.content);
                    }}
                  >
                    <Plus size={12} />
                    Create New Memo
                  </button>
                )}
              </div>
              {savedMemos.length > 0 && (
                <div className="inline-pills">
                  {savedMemos.map((m) => (
                    <button key={m.id} type="button" className="btn btn-secondary btn-sm" onClick={() => attachToExistingMemo(m.id)}>
                      Attach: {m.title} ({(m.scope?.tickers || []).join(", ")})
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {res.missing?.length > 0 && (
            <div className={`alert ${res.status === "clarification_needed" ? "alert-info" : "alert-warning"}`}>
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
            </div>
          )}

          {res.table?.length > 0 && (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Company</th>
                    <th>FY</th>
                    <th>Metric</th>
                    <th className="num">{isSec ? "Reported Value" : "Snapshot Value"}</th>
                    <th>Period End</th>
                    <th>{isSec ? "XBRL / Provenance" : "Record / Provenance"}</th>
                  </tr>
                </thead>
                <tbody>
                  {res.table.map((row, idx) => {
                    const firstEv = (res.citations || []).find((c) => (row.evidence_ids || []).includes(c.id));
                    const xbrlTag = row.calculation_id
                      ? "Calculated Ratio"
                      : !isSec ? (res.dataset_kind === "synthetic" ? "Synthetic fact" : "Snapshot record") : row.tag ||
                      (firstEv?.locator && firstEv.locator.includes(":") ? firstEv.locator.split(";")[0].trim() : null) ||
                      "XBRL Verified";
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
          )}

          {res.risk_comparison?.length > 0 && (
            <div className="stack-md">
              {res.risk_comparison.map((rc) => (
                <div key={rc.ticker} className="claim-item">
                  <div className="claim-meta">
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
                  <p className="muted-copy" style={{ marginTop: "6px" }}>{rc.qualification}</p>
                </div>
              ))}
            </div>
          )}

          {res.claims?.length > 0 && (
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
                      {(claim.evidence_ids || []).map((evId, cIdx) => (
                        <button key={evId} type="button" className="text-btn mono" onClick={() => jumpToCitation(evId)}>
                          [Source {cIdx + 1}]
                        </button>
                      ))}
                    </div>
                    <blockquote>“{claim.text}”</blockquote>
                  </div>
                );
              })}
            </div>
          )}

          <p className="muted-copy" style={{ fontStyle: "italic" }}>
            {datasetNotice(res.dataset_kind)} Research support only, not professional financial advice.
          </p>

          {(res.citations?.length > 0 || res.calculations?.length > 0 || res.trace?.length > 0) && (
            <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", borderTop: "1px solid var(--border)", paddingTop: "8px" }}>
              {res.citations?.length > 0 && (
                <button type="button" className="text-btn" onClick={() => setShowSources((v) => !v)}>
                  {showSources ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                  Sources ({res.citations.length})
                </button>
              )}
              {res.calculations?.length > 0 && (
                <button type="button" className="text-btn" onClick={() => setShowCalcs((v) => !v)}>
                  {showCalcs ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                  Calculations ({res.calculations.length})
                </button>
              )}
              {res.trace?.length > 0 && (
                <button type="button" className="text-btn" onClick={() => setShowAudit((v) => !v)}>
                  {showAudit ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                  Technical Lineage
                </button>
              )}
            </div>
          )}

          {showCalcs && res.calculations?.length > 0 && (
            <div className="calc-grid">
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

          {showAudit && res.trace?.length > 0 && (
            <div className="audit-drawer">
              <div className="transparency-strip">
                <div className="tp-item"><span>Intent</span><strong>{res.intent || "stopped"}</strong></div>
                <div className="tp-item"><span>Router</span><strong>{res.query_router || "semantic"}</strong></div>
                <div className="tp-item"><span>Model</span><strong>{res.model_backend}</strong></div>
                <div className="tp-item"><span>Retrieved</span><strong>{res.retrieved?.length ?? 0}</strong></div>
                <div className="tp-item"><span>Cited</span><strong>{res.citations?.length ?? 0}</strong></div>
              </div>
              {routeTrace?.metrics?.length > 0 && (
                <div className="inline-pills">
                  <span className="muted-copy">Metrics:</span>
                  {routeTrace.metrics.map((m) => (
                    <span key={m} className="pill pill-blue">{formatMetricLabel(m)}</span>
                  ))}
                </div>
              )}
              {executedNodes.length > 0 && (
                <div className="inline-pills">
                  <span className="muted-copy">Stages:</span>
                  {executedNodes.map((n, i) => (
                    <span key={`${n}-${i}`} className="pill mono">{n}</span>
                  ))}
                  <button type="button" className="text-btn" onClick={() => setShowTraceJson((v) => !v)}>
                    {showTraceJson ? "Hide JSON" : "Trace JSON"}
                  </button>
                </div>
              )}
              {showTraceJson && <pre className="trace-pre">{JSON.stringify(res.trace, null, 2)}</pre>}
            </div>
          )}

          {showSources && res.citations?.length > 0 && (
            <EvidenceDrawer
              datasetKind={res.dataset_kind}
              citations={res.citations || []}
              claims={res.claims || []}
              highlightId={highlightEvId}
              embedded
            />
          )}
        </div>
      </div>
    </div>
  );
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
  pendingPrompt,
  onClearPendingPrompt,
  filingScope,
  onExitFilingScope,
  onCreateMemoFromResult,
  authEpoch,
}) {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState("");
  const [activeConv, setActiveConv] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [renamingId, setRenamingId] = useState("");
  const [renameText, setRenameText] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const lastNonceRef = useRef(null);
  const lastFilingDocRef = useRef(null);
  const messagesEndRef = useRef(null);

  const companies = universe?.companies || [];
  const allTickers = useMemo(() => companies.map((c) => c.ticker), [companies]);
  const allYears = useMemo(
    () => Array.from(new Set(companies.flatMap((c) => c.years.map((y) => y.year)))).sort(),
    [companies]
  );

  const loadConversations = async (selectId = null) => {
    try {
      const res = await listConversations();
      const list = res.conversations || [];
      setConversations(list);
      if (selectId && list.some((c) => c.id === selectId)) {
        setActiveConvId(selectId);
      } else if (!activeConvId && list[0]?.id) {
        setActiveConvId(list[0].id);
      } else if (activeConvId && !list.some((c) => c.id === activeConvId)) {
        setActiveConvId(list[0]?.id || "");
      }
    } catch {
      setConversations([]);
    }
  };

  useEffect(() => {
    setConversations([]);
    setActiveConvId("");
    setActiveConv(null);
    loadConversations();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [universe?.snapshot, authEpoch]);

  useEffect(() => {
    if (!activeConvId) {
      setActiveConv(null);
      return;
    }
    let cancelled = false;
    getConversation(activeConvId)
      .then((c) => {
        if (!cancelled) setActiveConv(c);
      })
      .catch(() => {
        if (!cancelled) setActiveConv(null);
      });
    return () => {
      cancelled = true;
    };
  }, [activeConvId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeConv?.messages?.length, loading]);

  const startNewChat = async (customFilingScope = null, customTickers = null, customYears = null, customTitle = null) => {
    setError("");
    const fScope = customFilingScope;
    const conv = await createConversation({
      title: customTitle || (fScope ? `${fScope.ticker} FY${fScope.year} Filing Chat` : "New Research Chat"),
      tickers: fScope ? [fScope.ticker] : customTickers ?? tickers,
      fiscal_years: fScope ? [fScope.year] : customYears ?? years,
      filing_doc_id: fScope?.doc_id || null,
    });
    setActiveConv(conv);
    setActiveConvId(conv.id);
    await loadConversations(conv.id);
    return conv;
  };

  useEffect(() => {
    if (filingScope?.doc_id && filingScope.doc_id !== lastFilingDocRef.current) {
      lastFilingDocRef.current = filingScope.doc_id;
      startNewChat(filingScope);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filingScope?.doc_id]);

  const submitMessage = async (override = null) => {
    const qText = (override?.question ?? question).trim();
    const qTickers = override?.tickers ?? tickers;
    const qYears = override?.years ?? years;
    if (!qText) {
      setError("Enter a financial research question or follow-up to analyze.");
      return;
    }
    setLoading(true);
    setError("");
    const turnId = `turn-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`;
    try {
      let targetConv = activeConv;
      const needFreshConv =
        !targetConv ||
        targetConv.is_historical_snapshot ||
        (override && !filingScope && override.forceNew) ||
        (filingScope?.doc_id && targetConv?.filing_scope?.doc_id !== filingScope.doc_id);
      if (needFreshConv) {
        targetConv = await startNewChat(
          filingScope,
          qTickers,
          qYears,
          filingScope ? `${filingScope.ticker} FY${filingScope.year} Filing Chat` : qText.slice(0, 70)
        );
      }
      const updated = await sendConversationMessage(targetConv.id, {
        message: qText,
        tickers: filingScope ? null : qTickers,
        fiscal_years: filingScope ? null : qYears,
        mode,
        client_turn_id: turnId,
      });
      setActiveConv(updated);
      setQuestion("");
      await loadConversations(updated.id);
    } catch (err) {
      if (err.status === 429) {
        setError("Another analysis is currently running on the CPU model lock. Wait a moment and retry.");
      } else {
        setError(err.message || "Copilot request failed.");
      }
    } finally {
      setLoading(false);
      if (pendingPrompt) onClearPendingPrompt?.();
    }
  };

  useEffect(() => {
    if (pendingPrompt && pendingPrompt.nonce !== lastNonceRef.current) {
      lastNonceRef.current = pendingPrompt.nonce;
      submitMessage({ ...pendingPrompt, forceNew: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingPrompt]);

  const handleRenameSubmit = async (cid) => {
    if (!renameText.trim()) {
      setRenamingId("");
      return;
    }
    try {
      const updated = await updateConversation(cid, { title: renameText.trim() });
      if (activeConv?.id === cid) setActiveConv(updated);
      await loadConversations(cid);
    } catch (err) {
      setError(err.message || "Could not rename chat.");
    } finally {
      setRenamingId("");
    }
  };

  const handleDeleteConv = async (cid) => {
    try {
      await deleteConversation(cid);
      if (activeConvId === cid) {
        setActiveConvId("");
        setActiveConv(null);
      }
      await loadConversations();
    } catch (err) {
      setError(err.message || "Could not delete chat.");
    }
  };

  const toggleTicker = (t) => setTickers((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));
  const toggleYear = (y) => setYears((prev) => (prev.includes(y) ? prev.filter((x) => x !== y) : [...prev, y].sort()));

  const effectiveFilingLock = activeConv?.filing_scope || filingScope;
  const messages = activeConv?.messages || [];
  const lastCtx = activeConv?.last_context || {};

  return (
    <div className="assistant-frame">
      {/* Compact Header Strip matching Screenshot 5/6 cleanly while preserving full drawer */}
      <div className="assistant-toolbar">
        <div className="inline-pills">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setDrawerOpen((v) => !v)}
          >
            <MessageSquare size={13} />
            Chats ({conversations.length})
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => {
              lastFilingDocRef.current = null;
              onExitFilingScope?.();
              startNewChat(null, tickers, years, "New Research Chat");
              setDrawerOpen(false);
            }}
          >
            <Plus size={13} />
            New Chat
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setDrawerOpen(true)}
          >
            <SlidersHorizontal size={13} />
            Scope &amp; Mode
          </button>
        </div>

        <div className="inline-pills">
          {effectiveFilingLock ? (
            <>
              <span className="pill pill-dark"><Lock size={11} /> {effectiveFilingLock.ticker} FY{effectiveFilingLock.year}</span>
              <button
                type="button"
                className="text-btn"
                onClick={() => {
                  lastFilingDocRef.current = null;
                  onExitFilingScope?.();
                  startNewChat(null, allTickers.slice(0, 2), allYears.slice(-2), "New Research Chat");
                }}
              >
                Unlock
              </button>
            </>
          ) : (
            <>
              <span className="pill pill-dark">{tickers.length ? tickers.join(", ") : "Auto"}</span>
              <span className="pill">{years.length ? years.map((y) => `FY${y}`).join(", ") : "All FYs"}</span>
              {lastCtx.tickers?.length > 0 && (
                <span className="pill pill-soft">
                  Context: {lastCtx.tickers.join(", ")}
                </span>
              )}
            </>
          )}
        </div>
      </div>

      {/* Slide-over Chats & Scope Filters Drawer */}
      {drawerOpen && (
        <div className="assistant-drawer-backdrop" onClick={() => setDrawerOpen(false)}>
          <div className="assistant-drawer-panel" onClick={(e) => e.stopPropagation()}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h3 style={{ fontSize: "14px" }}>Research History &amp; Filters</h3>
              <button type="button" className="icon-btn" onClick={() => setDrawerOpen(false)} aria-label="Close drawer">
                <X size={16} />
              </button>
            </div>

            <div className="stack-md" style={{ gap: "6px", maxHeight: "230px", overflowY: "auto" }}>
              {conversations.length === 0 ? (
                <span className="muted-empty">No saved conversations yet.</span>
              ) : (
                conversations.map((c) => {
                  const isSelected = c.id === activeConvId;
                  return (
                    <div key={c.id} className={`history-item ${isSelected ? "history-item-active" : ""}`}>
                      {renamingId === c.id ? (
                        <div className="inline-pills">
                          <input
                            type="text"
                            className="text-input"
                            value={renameText}
                            onChange={(e) => setRenameText(e.target.value)}
                            onKeyDown={(e) => e.key === "Enter" && handleRenameSubmit(c.id)}
                            autoFocus
                          />
                          <button type="button" className="text-btn" onClick={() => handleRenameSubmit(c.id)}>Save</button>
                        </div>
                      ) : (
                        <>
                          <div
                            className="history-top"
                            onClick={() => {
                              setActiveConvId(c.id);
                              setDrawerOpen(false);
                            }}
                          >
                            <span className="pill" style={{ fontSize: "10.5px" }}>
                              {c.filing_scope ? `Filing: ${c.filing_scope.ticker}` : `${c.message_count || 0} msgs`}
                            </span>
                            <div className="inline-pills" style={{ gap: "2px" }} onClick={(e) => e.stopPropagation()}>
                              <button
                                type="button"
                                className="icon-btn"
                                onClick={() => {
                                  setRenamingId(c.id);
                                  setRenameText(c.title);
                                }}
                                title="Rename"
                              >
                                <Pencil size={12} />
                              </button>
                              <button
                                type="button"
                                className="icon-btn"
                                onClick={() => handleDeleteConv(c.id)}
                                title="Delete"
                              >
                                <Trash2 size={12} />
                              </button>
                            </div>
                          </div>
                          <div
                            className="history-q"
                            onClick={() => {
                              setActiveConvId(c.id);
                              setDrawerOpen(false);
                            }}
                          >
                            {c.title}
                          </div>
                        </>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            <div className="audit-drawer">
              <div className="inline-pills" style={{ justifyContent: "space-between" }}>
                <span className="field-label">Companies</span>
                <div>
                  <button type="button" className="text-btn" onClick={() => setTickers(allTickers)}>All</button>
                  <button type="button" className="text-btn" onClick={() => setTickers([])}>Auto</button>
                </div>
              </div>
              <div className="chip-wrap">
                {companies.map((c) => (
                  <button
                    key={c.ticker}
                    type="button"
                    className={`scope-chip ${tickers.includes(c.ticker) ? "scope-chip-active" : ""}`}
                    onClick={() => toggleTicker(c.ticker)}
                  >
                    {c.ticker}
                  </button>
                ))}
              </div>

              <span className="field-label">Fiscal Years</span>
              <div className="chip-wrap">
                {allYears.map((yr) => (
                  <button
                    key={yr}
                    type="button"
                    className={`scope-chip ${years.includes(yr) ? "scope-chip-active" : ""}`}
                    onClick={() => toggleYear(yr)}
                  >
                    FY{yr}
                  </button>
                ))}
              </div>

              <div className="field-block">
                <label htmlFor="mode-select" className="field-label">Pipeline Mode</label>
                <select id="mode-select" className="select-input" value={mode} onChange={(e) => setMode(e.target.value)}>
                  {MODES.map((m) => (
                    <option key={m.id} value={m.id}>{m.label}</option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Scrollable Chat Stream (Exact Reference Visuals: Screenshots 5 & 6) */}
      <div className="assistant-stream">
        {activeConv?.is_historical_snapshot && (
          <div className="alert alert-warning">
            <strong>Historical Snapshot Thread:</strong> Recorded against <code>{activeConv.snapshot_id}</code>.
            Click <strong>New Chat</strong> to query the active snapshot.
          </div>
        )}

        {messages.length === 0 && !loading && (
          <div className="chat-bot-row">
            <div className="chat-bot-badge" aria-hidden="true">
              <Bot size={15} />
            </div>
            <div className="chat-bot-outer">
              <div className="chat-bot-inner" style={{ padding: "12px 16px" }}>
                {universe?.kind === "sec" ? "Ask about historical SEC filings, financial statements, ratios, or risk disclosures." : "Explore financial metrics, ratios, and report excerpts in the active snapshot."}
              </div>
            </div>
          </div>
        )}

        {messages.map((turn, idx) =>
          turn.role === "user" ? (
            <div key={turn.id} className="chat-user-row">
              <div className="chat-user-bubble">
                <span>{turn.content}</span>
                <User size={15} style={{ flexShrink: 0 }} />
              </div>
              {turn.resolved_question && turn.resolved_question !== turn.content && (
                <span className="muted-copy" style={{ fontSize: "11px" }}>
                  Resolved as: <em>{turn.resolved_question}</em>
                </span>
              )}
            </div>
          ) : (
            <AssistantTurnCard
              key={turn.id}
              turn={turn}
              isLatest={idx === messages.length - 1}
              onCreateMemoFromResult={onCreateMemoFromResult}
            />
          )
        )}

        {loading && (
          <div className="chat-bot-row">
            <div className="chat-bot-badge">
              <Bot size={15} />
            </div>
            <div className="chat-bot-outer">
              <div className="chat-bot-inner loading-panel">
                <div className="spinner" aria-hidden="true" />
                <span>Analyzing {universe?.kind === "sec" ? "SEC filings and XBRL facts" : "snapshot reports and figures"}...</span>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {error && (
        <div className="alert alert-danger" style={{ margin: "0 18px 10px" }}>
          {error}
        </div>
      )}

      {lastCtx.tickers?.length > 0 && !effectiveFilingLock && (
        <div className="inline-pills" style={{ padding: "0 18px 8px" }}>
          {FOLLOWUP_SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              className="scope-chip"
              disabled={loading}
              onClick={() => submitMessage({ question: s })}
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Pinned Bottom Input Bar (Screenshots 5 & 6) */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitMessage();
        }}
        className="chat-composer-bar"
      >
        <textarea
          id="question-box"
          rows={1}
          className="chat-input-outline"
          placeholder={
            effectiveFilingLock
              ? `Ask about ${effectiveFilingLock.ticker} FY${effectiveFilingLock.year} financials or disclosures...`
              : "Ask a question about reports or company financials..."
          }
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submitMessage();
            }
          }}
          disabled={loading || activeConv?.is_historical_snapshot}
        />
        <button
          type="submit"
          className={`chat-send-circle ${question.trim() ? "chat-send-circle-ready" : ""}`}
          disabled={loading || activeConv?.is_historical_snapshot || !question.trim()}
          aria-label="Send message"
        >
          <SendHorizontal size={16} />
        </button>
      </form>
    </div>
  );
}
