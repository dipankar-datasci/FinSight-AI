import { datasetNotice, datasetLabel } from "../provenance";
import React, { useEffect, useMemo, useState } from "react";
import { BookOpen, Eye, FileEdit, Plus, Save, Trash2 } from "lucide-react";
import { createMemo, deleteMemo, deleteMemoItem, getMemo, listMemos, updateMemo } from "../api";
import { formatMetricLabel } from "../format";
import MemoReportPreview from "./MemoReportPreview";

const DEFAULT_METRICS = [
  "revenue",
  "operating_income",
  "net_income",
  "operating_margin_pct",
  "net_margin_pct",
  "current_ratio",
  "operating_cash_flow",
];

export default function ResearchMemosTab({ universe, memoDraft, onClearMemoDraft }) {
  const companies = universe?.companies || [];
  const allYears = useMemo(
    () => Array.from(new Set(companies.flatMap((c) => c.years.map((y) => y.year)))).sort(),
    [companies]
  );

  const [memos, setMemos] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [activeMemo, setActiveMemo] = useState(null);
  const [viewMode, setViewMode] = useState("edit");
  const [showCreateForm, setShowCreateForm] = useState(false);

  const [title, setTitle] = useState("");
  const [template, setTemplate] = useState("company_brief");
  const [formTickers, setFormTickers] = useState([]);
  const [formYears, setFormYears] = useState([]);
  const [formTags, setFormTags] = useState("");
  const [formNotes, setFormNotes] = useState("");
  const [pendingRequestId, setPendingRequestId] = useState(null);

  const [editTitle, setEditTitle] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [editTags, setEditTags] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [error, setError] = useState("");

  const refreshList = async (selectId = null) => {
    try {
      const res = await listMemos();
      const list = res.memos || [];
      setMemos(list);
      const target = selectId || selectedId || list[0]?.id || "";
      if (target && list.some((m) => m.id === target)) {
        setSelectedId(target);
      } else if (!list.length) {
        setSelectedId("");
        setActiveMemo(null);
      }
    } catch (err) {
      setError(err.message || "Failed to load saved memos.");
    }
  };

  useEffect(() => {
    refreshList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [universe?.snapshot]);

  useEffect(() => {
    if (!selectedId) {
      setActiveMemo(null);
      return;
    }
    let cancelled = false;
    getMemo(selectedId)
      .then((m) => {
        if (!cancelled) {
          setActiveMemo(m);
          setEditTitle(m.title);
          setEditNotes(m.notes || "");
          setEditTags((m.tags || []).join(", "));
          setConfirmDelete(false);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Could not load memo.");
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  useEffect(() => {
    if (!memoDraft) return;
    const availTickers = new Set(companies.map((c) => c.ticker));
    const validTickers = (memoDraft.tickers || []).filter((t) => availTickers.has(t)).slice(0, 2);
    const validYears = (memoDraft.years || []).filter((y) => allYears.includes(y)).slice(-3);
    const tmpl = validTickers.length >= 2 ? "peer_comparison" : "company_brief";
    setTemplate(tmpl);
    setFormTickers(validTickers.length ? validTickers : companies.slice(0, tmpl === "peer_comparison" ? 2 : 1).map((c) => c.ticker));
    setFormYears(validYears.length ? validYears : allYears.slice(-2));
    setTitle(memoDraft.title || `${validTickers.join(" vs ")} Research Brief`);
    setFormNotes(memoDraft.notes || "");
    setFormTags((memoDraft.tags || []).join(", "));
    setPendingRequestId(memoDraft.source_request_id || null);
    setShowCreateForm(true);
    setStatusMsg(memoDraft.notice || "");
    onClearMemoDraft?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [memoDraft]);

  const toggleFormTicker = (t) => {
    const cap = template === "company_brief" ? 1 : 2;
    setFormTickers((prev) => {
      if (prev.includes(t)) return prev.filter((x) => x !== t);
      if (cap === 1) return [t];
      if (prev.length >= 2) return [prev[1], t];
      return [...prev, t];
    });
  };

  const toggleFormYear = (y) => {
    setFormYears((prev) => {
      if (prev.includes(y)) return prev.length > 1 ? prev.filter((x) => x !== y) : prev;
      if (prev.length >= 3) return [...prev.slice(1), y].sort();
      return [...prev, y].sort();
    });
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setError("");
    setStatusMsg("");
    setBusy(true);
    try {
      const created = await createMemo({
        title: title.trim(),
        template,
        tickers: formTickers,
        fiscal_years: formYears,
        metrics: DEFAULT_METRICS,
        notes: formNotes,
        tags: formTags.split(",").map((s) => s.trim()).filter(Boolean),
        source_request_id: pendingRequestId,
      });
      setShowCreateForm(false);
      setPendingRequestId(null);
      setSelectedId(created.id);
      setActiveMemo(created);
      setEditTitle(created.title);
      setEditNotes(created.notes || "");
      setEditTags((created.tags || []).join(", "));
      setStatusMsg("Research memo created.");
      refreshList(created.id);
    } catch (err) {
      setError(err.message || "Could not create memo.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveNotes = async (e) => {
    e.preventDefault();
    if (!activeMemo) return;
    setBusy(true);
    setError("");
    setStatusMsg("");
    try {
      const updated = await updateMemo(activeMemo.id, {
        title: editTitle.trim() || activeMemo.title,
        notes: editNotes,
        tags: editTags.split(",").map((s) => s.trim()).filter(Boolean),
      });
      setActiveMemo(updated);
      setStatusMsg("Analyst notes & metadata saved.");
      refreshList(updated.id);
    } catch (err) {
      setError(err.message || "Failed to update memo.");
    } finally {
      setBusy(false);
    }
  };

  const handleRemoveItem = async (itemId) => {
    if (!activeMemo) return;
    setBusy(true);
    setError("");
    try {
      const updated = await deleteMemoItem(activeMemo.id, itemId);
      setActiveMemo(updated);
      refreshList(updated.id);
    } catch (err) {
      setError(err.message || "Failed to remove item.");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteMemo = async () => {
    if (!activeMemo) return;
    setBusy(true);
    setError("");
    try {
      await deleteMemo(activeMemo.id);
      setConfirmDelete(false);
      setActiveMemo(null);
      setSelectedId("");
      setStatusMsg("Research memo deleted.");
      refreshList();
    } catch (err) {
      setError(err.message || "Failed to delete memo.");
    } finally {
      setBusy(false);
    }
  };

  const startBlankMemo = () => {
    setTemplate("company_brief");
    setFormTickers(companies.slice(0, 1).map((c) => c.ticker));
    setFormYears(allYears.slice(-2));
    setTitle("");
    setFormNotes("");
    setFormTags("");
    setPendingRequestId(null);
    setShowCreateForm(true);
    setError("");
  };

  return (
    <div className="memo-layout">
      <aside className="memo-sidebar no-print">
        <div className="memo-sidebar-head">
          <h3>Memos ({memos.length})</h3>
          <button type="button" className="btn btn-primary btn-sm" onClick={startBlankMemo}>
            <Plus size={13} />
            New Memo
          </button>
        </div>

        <div className="memo-sidebar-list">
          {memos.length === 0 ? (
            <p className="muted-empty" style={{ padding: "10px 6px" }}>
              No saved memos yet. Create a memo or save findings from AI Assistant.
            </p>
          ) : (
            memos.map((m) => (
              <button
                key={m.id}
                type="button"
                className={`history-item ${selectedId === m.id && !showCreateForm ? "history-item-active" : ""}`}
                onClick={() => {
                  setShowCreateForm(false);
                  setSelectedId(m.id);
                }}
              >
                <div className="history-top">
                  <span className="pill pill-dark" style={{ fontSize: "10.5px" }}>{(m.scope?.tickers || []).join(" vs ")}</span>
                  <span className="muted-copy" style={{ fontSize: "11px" }}>{m.item_count} item{m.item_count === 1 ? "" : "s"}</span>
                </div>
                <div className="history-q">{m.title}</div>
                {m.is_historical_snapshot && <span className="pill pill-warn">Historical</span>}
                {m.dataset_kind !== "sec" && <span className="pill pill-warn">{datasetLabel(m.dataset_kind)}</span>}
              </button>
            ))
          )}
        </div>
      </aside>

      <div className="stack-md" style={{ minWidth: 0 }}>
        {error && <div className="alert alert-danger no-print">{error}</div>}
        {statusMsg && <div className="alert alert-info no-print">{statusMsg}</div>}

        {showCreateForm && (
          <section className="panel no-print">
            <div className="panel-head">
              <h3>Create Verified Research Memo</h3>
              <button type="button" className="text-btn" onClick={() => setShowCreateForm(false)}>Cancel</button>
            </div>
            <form onSubmit={handleCreate} className="stack-md">
              <div className="two-col">
                <div className="field-block">
                  <label htmlFor="memo-title" className="field-label">Memo Title</label>
                  <input
                    id="memo-title"
                    type="text"
                    className="text-input"
                    required
                    placeholder="e.g. Apple FY2023–FY2024 Margin & Risk Brief"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
                </div>
                <div className="field-block">
                  <label htmlFor="memo-template" className="field-label">Report Template</label>
                  <select
                    id="memo-template"
                    className="select-input"
                    value={template}
                    onChange={(e) => {
                      const next = e.target.value;
                      setTemplate(next);
                      if (next === "company_brief" && formTickers.length > 1) {
                        setFormTickers(formTickers.slice(0, 1));
                      } else if (next === "peer_comparison" && formTickers.length < 2 && companies.length >= 2) {
                        const extra = companies.find((c) => !formTickers.includes(c.ticker))?.ticker;
                        if (extra) setFormTickers([...formTickers, extra]);
                      }
                    }}
                  >
                    <option value="company_brief">Company Research Brief (1 issuer, 1–3 FYs)</option>
                    <option value="peer_comparison">Peer Comparison Brief (2 issuers, 1–3 FYs)</option>
                  </select>
                </div>
              </div>

              <div className="two-col">
                <div className="field-block">
                  <span className="field-label">Companies (select {template === "company_brief" ? "1" : "2"})</span>
                  <div className="chip-wrap">
                    {companies.map((c) => (
                      <button
                        key={c.ticker}
                        type="button"
                        className={`scope-chip ${formTickers.includes(c.ticker) ? "scope-chip-active" : ""}`}
                        onClick={() => toggleFormTicker(c.ticker)}
                      >
                        {c.ticker}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="field-block">
                  <span className="field-label">Fiscal Years (1–3)</span>
                  <div className="chip-wrap">
                    {allYears.map((yr) => (
                      <button
                        key={yr}
                        type="button"
                        className={`scope-chip ${formYears.includes(yr) ? "scope-chip-active" : ""}`}
                        onClick={() => toggleFormYear(yr)}
                      >
                        FY{yr}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="field-block">
                <label htmlFor="memo-tags" className="field-label">Tags (comma-separated)</label>
                <input
                  id="memo-tags"
                  type="text"
                  className="text-input"
                  placeholder="e.g. FY24-review, supply-chain, peer-comp"
                  value={formTags}
                  onChange={(e) => setFormTags(e.target.value)}
                />
              </div>

              <div className="field-block">
                <label htmlFor="memo-notes" className="field-label">Analyst Notes (kept separate from verified evidence)</label>
                <textarea
                  id="memo-notes"
                  rows={3}
                  className="textarea-input"
                  placeholder="Add thesis commentary, open questions, or risk observations..."
                  value={formNotes}
                  onChange={(e) => setFormNotes(e.target.value)}
                />
              </div>

              {pendingRequestId && (
                <div className="alert alert-info">
                  Attaching verified Copilot finding (<code>{pendingRequestId}</code>) on creation.
                </div>
              )}

              <div>
                <button type="submit" className="btn btn-primary" disabled={busy}>
                  <Plus size={14} />
                  {busy ? "Creating Memo..." : "Create & Attach Verified Financials"}
                </button>
              </div>
            </form>
          </section>
        )}

        {!showCreateForm && !activeMemo && (
          <section className="panel empty-workspace">
            <BookOpen size={28} style={{ color: "var(--accent)" }} />
            <h3>Research Memos &amp; Exportable Reports</h3>
            <p style={{ maxWidth: "480px" }}>
              Combine snapshot financial tables, multi-year charts, Copilot citations, and screening results into clean
              research memos ready for Markdown or PDF export.
            </p>
            <button type="button" className="btn btn-primary" onClick={startBlankMemo}>
              <Plus size={14} />
              Create Your First Research Memo
            </button>
          </section>
        )}

        {!showCreateForm && activeMemo && (
          <>
            {activeMemo.dataset_kind !== "sec" && <div className="alert alert-warning no-print">{datasetNotice(activeMemo.dataset_kind)}</div>}
            <section className="panel controls-bar no-print" style={{ alignItems: "center", padding: "12px 16px" }}>
              <div className="range-pill-bar">
                <button
                  type="button"
                  className={`range-pill ${viewMode === "edit" ? "range-pill-active" : ""}`}
                  onClick={() => setViewMode("edit")}
                  style={{ display: "inline-flex", alignItems: "center", gap: "5px" }}
                >
                  <FileEdit size={13} />
                  Edit Notes &amp; Evidence
                </button>
                <button
                  type="button"
                  className={`range-pill ${viewMode === "preview" ? "range-pill-active" : ""}`}
                  onClick={() => setViewMode("preview")}
                  style={{ display: "inline-flex", alignItems: "center", gap: "5px" }}
                >
                  <Eye size={13} />
                  Report Preview &amp; Export
                </button>
              </div>

              <div>
                {!confirmDelete ? (
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setConfirmDelete(true)}>
                    <Trash2 size={13} />
                    Delete Memo
                  </button>
                ) : (
                  <div className="inline-pills">
                    <span className="muted-copy">Confirm delete?</span>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      style={{ background: "#b91c1c", color: "#ffffff" }}
                      onClick={handleDeleteMemo}
                      disabled={busy}
                    >
                      Yes, Delete
                    </button>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => setConfirmDelete(false)}>
                      Cancel
                    </button>
                  </div>
                )}
              </div>
            </section>

            {viewMode === "preview" ? (
              <MemoReportPreview memo={activeMemo} />
            ) : (
              <div className="stack-md no-print">
                <section className="panel">
                  <div className="panel-head">
                    <h3>Analyst Commentary &amp; Metadata</h3>
                    <span className="muted-count">
                      {(activeMemo.scope?.tickers || []).join(", ")} · {(activeMemo.scope?.fiscal_years || []).map((y) => `FY${y}`).join(", ")}
                    </span>
                  </div>
                  <form onSubmit={handleSaveNotes} className="stack-md">
                    <div className="two-col">
                      <div className="field-block">
                        <label htmlFor="edit-title" className="field-label">Title</label>
                        <input id="edit-title" type="text" className="text-input" value={editTitle} onChange={(e) => setEditTitle(e.target.value)} required />
                      </div>
                      <div className="field-block">
                        <label htmlFor="edit-tags" className="field-label">Tags</label>
                        <input id="edit-tags" type="text" className="text-input" value={editTags} onChange={(e) => setEditTags(e.target.value)} />
                      </div>
                    </div>
                    <div className="field-block">
                      <label htmlFor="edit-notes" className="field-label">Analyst Notes (does not alter attached filing evidence)</label>
                      <textarea id="edit-notes" rows={4} className="textarea-input" value={editNotes} onChange={(e) => setEditNotes(e.target.value)} />
                    </div>
                    <div>
                      <button type="submit" className="btn btn-primary btn-sm" disabled={busy}>
                        <Save size={13} />
                        {busy ? "Saving..." : "Save Notes"}
                      </button>
                    </div>
                  </form>
                </section>

                <section className="panel">
                  <div className="panel-head">
                    <h3>Attached Verified Findings ({activeMemo.items?.length || 0})</h3>
                    <span className="muted-copy">Attach additional Copilot answers or Risk Screener checks.</span>
                  </div>
                  <div className="stack-md">
                    {(activeMemo.items || []).map((it) => (
                      <div key={it.id} className="calc-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px" }}>
                        <div>
                          <div className="inline-pills" style={{ marginBottom: "4px" }}>
                            <span className="pill pill-dark">{it.item_type}</span>
                            {it.source_request_id && <span className="pill mono">{it.source_request_id}</span>}
                          </div>
                          <div className="muted-copy">
                            {it.item_type === "analytics_snapshot" &&
                              `${it.payload?.rows?.length || 0} financial metric cells (${(it.payload?.metrics || []).map(formatMetricLabel).slice(0, 4).join(", ")}...)`}
                            {it.item_type === "query_result" && (it.payload?.question || "Attached copilot finding")}
                            {it.item_type === "screening_result" &&
                              `${it.payload?.results?.length || 0} risk screening checks (FY${it.payload?.fiscal_year})`}
                          </div>
                        </div>
                        <button type="button" className="icon-btn icon-btn-danger" onClick={() => handleRemoveItem(it.id)} disabled={busy} title="Remove item">
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                  </div>
                </section>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
