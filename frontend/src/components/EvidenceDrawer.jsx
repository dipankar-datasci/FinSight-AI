import { datasetLabel, sourceLabel, hasSecSource } from "../provenance";
import React, { useEffect, useRef, useState } from "react";
import { ExternalLink, FileSearch, X } from "lucide-react";
import { getEvidenceContext } from "../api";

function buildJumpUrl(item, matchedQuote = "") {
  const sourceUrl = item?.source_url;
  if (typeof sourceUrl !== "string" || !sourceUrl.startsWith("https://")) return null;
  if (item.kind === "text") {
    const clean = (matchedQuote || item.text || "").slice(0, 220).replace(/\s+/g, " ").trim();
    if (!clean) return sourceUrl;
    const words = clean.split(" ");
    if (words.length <= 8) return `${sourceUrl}#:~:text=${encodeURIComponent(clean)}`;
    return `${sourceUrl}#:~:text=${encodeURIComponent(words.slice(0, 6).join(" "))},${encodeURIComponent(words.slice(-4).join(" "))}`;
  }
  const m = String(item.text || "").match(/:\s*(-?\d+)\s+USD/);
  if (m) {
    const rawNum = Number(m[1]);
    if (Number.isFinite(rawNum) && Math.abs(rawNum) >= 1_000_000) {
      const millions = Math.round(Math.abs(rawNum) / 1_000_000).toLocaleString("en-US");
      return `${sourceUrl}#:~:text=${encodeURIComponent(millions)}`;
    }
  }
  return sourceUrl;
}

function renderHighlightedText(fullText, quoteText, expanded) {
  if (!quoteText) {
    const isLong = fullText.length > 340;
    const shown = expanded || !isLong ? fullText : `${fullText.slice(0, 340)}...`;
    return { node: shown, isLong };
  }
  const idx = fullText.toLowerCase().indexOf(quoteText.toLowerCase());
  if (idx === -1) {
    const isLong = fullText.length > 340;
    const shown = expanded || !isLong ? fullText : `${fullText.slice(0, 340)}...`;
    return { node: shown, isLong };
  }
  const endIdx = idx + quoteText.length;
  let winStart = 0;
  let winEnd = fullText.length;
  if (!expanded && fullText.length > 400) {
    winStart = Math.max(0, idx - 110);
    winEnd = Math.min(fullText.length, endIdx + 140);
  }
  const prefix = (winStart > 0 ? "..." : "") + fullText.slice(winStart, idx);
  const match = fullText.slice(idx, endIdx);
  const suffix = fullText.slice(endIdx, winEnd) + (winEnd < fullText.length ? "..." : "");
  return {
    node: (
      <>
        {prefix}
        <mark className="quote-highlight">{match}</mark>
        {suffix}
      </>
    ),
    isLong: fullText.length > 400,
  };
}

function FilingContextModal({ ctx, loading, error, matchedQuote, onClose, datasetKind }) {
  const kind = ctx?.dataset_kind || datasetKind;
  const isSec = kind === "sec";
  const anchorRef = useRef(null);

  useEffect(() => {
    if (ctx && anchorRef.current) {
      anchorRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [ctx]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const targetNode = (() => {
    if (!ctx?.target_text) return null;
    if (matchedQuote) {
      const idx = ctx.target_text.toLowerCase().indexOf(matchedQuote.toLowerCase());
      if (idx >= 0) {
        return (
          <>
            {ctx.target_text.slice(0, idx)}
            <mark ref={anchorRef} className="modal-target-mark">
              {ctx.target_text.slice(idx, idx + matchedQuote.length)}
            </mark>
            {ctx.target_text.slice(idx + matchedQuote.length)}
          </>
        );
      }
    }
    return (
      <mark ref={anchorRef} className="modal-target-mark">
        {ctx.target_text}
      </mark>
    );
  })();

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Filing Source Location Viewer" onClick={onClose}>
      <div className="modal-dialog" onClick={(e) => e.stopPropagation()}>
        <header className="modal-head">
          <div>
            <div className="inline-pills">
              {ctx && <span className="pill pill-dark">{ctx.ticker}</span>}
              {ctx && <span className="pill">FY{ctx.fiscal_year}</span>}
              {ctx?.form && isSec && <span className="pill pill-blue">Form {ctx.form}</span>}
              {!isSec && <span className="pill pill-warn">{datasetLabel(kind)}</span>}
              {ctx?.section_title && <span className="pill pill-soft">{ctx.section_title}</span>}
            </div>
            <h3 className="modal-title">
              {ctx ? `${ctx.company || ctx.ticker} — Filing Source Context` : "Loading Filing Source..."}
            </h3>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close modal">
            <X size={18} />
          </button>
        </header>

        {loading && (
          <div className="loading-panel">
            <div className="spinner" aria-hidden="true" />
            <span>Locating exact position inside the {isSec ? "Form 10-K filing" : "source report"}...</span>
          </div>
        )}

        {error && <div className="alert alert-danger">{error}</div>}

        {ctx && !loading && (
          <div className="stack-md">
            <div className="modal-meta-grid">
              <div>
                <span>Filing Position</span>
                <strong className="mono">{ctx.locator}</strong>
              </div>
              <div>
                <span>{isSec ? "SEC Accession & Filing Date" : "Document ID & Date"}</span>
                <strong className="mono">
                  {ctx.doc_id} {ctx.filed_date ? `· Filed ${ctx.filed_date}` : ""}
                </strong>
              </div>
              {ctx.period_end && (
                <div>
                  <span>Fiscal Period</span>
                  <strong className="mono">
                    {ctx.period_start ? `${ctx.period_start} to ` : ""}{ctx.period_end}
                  </strong>
                </div>
              )}
              {ctx.tag && (
                <div>
                  <span>{isSec ? "XBRL Concept" : "Fixture / record concept"}</span>
                  <strong className="mono">{ctx.tag}</strong>
                </div>
              )}
            </div>

            <div className="modal-context-body">
              {ctx.in_filing_match ? (
                <p>
                  {ctx.before_text && <span className="ctx-surrounding">{ctx.before_text} </span>}
                  {targetNode}
                  {ctx.after_text && <span className="ctx-surrounding"> {ctx.after_text}</span>}
                </p>
              ) : (
                <div className="alert alert-info">
                  <strong>{isSec ? "Direct SEC XBRL Statement Record:" : "Snapshot Financial Record:"}</strong> <span className="mono">{ctx.target_text}</span>
                </div>
              )}
            </div>

            <div className="modal-foot">
              <span className="muted-copy">
                Highlighted text marks the matching excerpt in the stored source.
              </span>
              {hasSecSource(kind, ctx.source_url) && (
                <a className="btn btn-secondary btn-sm" href={buildJumpUrl(ctx, matchedQuote)} target="_blank" rel="noreferrer">
                  Open on SEC EDGAR
                  <ExternalLink size={12} />
                </a>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function EvidenceCard({ item, highlighted = false, matchedQuote = "", onInspectLocation, datasetKind }) {
  const [expanded, setExpanded] = useState(false);
  const text = item.text || "";
  const { node, isLong } = renderHighlightedText(text, matchedQuote, expanded);
  const hasHttpLink = hasSecSource(datasetKind, item.source_url);
  const jumpUrl = hasHttpLink ? buildJumpUrl(item, matchedQuote) : null;

  return (
    <article className={`evidence-card ${highlighted ? "evidence-card-highlight" : ""}`} id={`ev-${item.id}`}>
      <header className="evidence-head">
        <div className="evidence-tags">
          <span className="pill pill-dark">{item.ticker}</span>
          <span className="pill">FY{item.fiscal_year}</span>
          {item.section && <span className="pill pill-soft">Item {item.section.toUpperCase()}</span>}
          <span className="pill">{sourceLabel(datasetKind, item.kind)}</span>
        </div>
        {hasHttpLink && (
          <a className="ext-link" href={jumpUrl || item.source_url} target="_blank" rel="noreferrer">
            SEC EDGAR
            <ExternalLink size={11} />
          </a>
        )}
      </header>

      {(item.locator || item.doc_id) && (
        <div className="locator-bar">
          <div className="locator-info">
            {item.locator && <span className="locator-text">{item.locator}</span>}
            {item.doc_id && <code className="locator-doc">{datasetKind === "sec" ? "Accession" : "Document"}: {item.doc_id}</code>}
          </div>
          {onInspectLocation && (
            <button type="button" className="locator-btn" onClick={() => onInspectLocation(item, matchedQuote)}>
              <FileSearch size={12} />
              View in Filing
            </button>
          )}
        </div>
      )}

      <p className="evidence-body">{node}</p>
      {isLong && (
        <button type="button" className="text-btn" onClick={() => setExpanded((e) => !e)}>
          {expanded ? "Show less" : "Read full excerpt"}
        </button>
      )}
    </article>
  );
}

export function EvidenceDrawer({ citations = [], claims = [], highlightId = null, title = "Sources & Citations", embedded = false, datasetKind }) {
  const [modalState, setModalState] = useState({ open: false, loading: false, ctx: null, error: "", matchedQuote: "" });

  if (!citations.length) {
    return null;
  }

  const quoteByEvId = {};
  for (const c of claims) {
    for (const id of c.evidence_ids || []) {
      if (!quoteByEvId[id] && c.text) quoteByEvId[id] = c.text;
    }
  }

  const handleInspectLocation = async (item, matchedQuote) => {
    setModalState({ open: true, loading: true, ctx: null, error: "", matchedQuote });
    try {
      const ctx = await getEvidenceContext(item.id);
      if (datasetKind && ctx.dataset_kind && datasetKind !== ctx.dataset_kind) {
        throw new Error("This citation belongs to a different dataset. Its saved excerpt is still available.");
      }
      setModalState({ open: true, loading: false, ctx, error: "", matchedQuote });
    } catch (err) {
      setModalState({
        open: true,
        loading: false,
        ctx: null,
        error: err.message || "Could not load filing context.",
        matchedQuote,
      });
    }
  };

  const inner = (
    <>
      {embedded ? (
        <div className="copilot-section-label">
          <span>{title}</span>
          <span>{citations.length} cited source{citations.length === 1 ? "" : "s"}</span>
        </div>
      ) : (
        <div className="panel-head">
          <h3>{title}</h3>
          <span className="muted-count">{citations.length} cited source{citations.length === 1 ? "" : "s"}</span>
        </div>
      )}
      <div className="evidence-grid">
        {citations.map((item) => (
          <EvidenceCard
            key={item.id}
            item={item}
            datasetKind={datasetKind}
            highlighted={highlightId === item.id}
            matchedQuote={quoteByEvId[item.id] || ""}
            onInspectLocation={handleInspectLocation}
          />
        ))}
      </div>

      {modalState.open && (
        <FilingContextModal
          ctx={modalState.ctx}
          datasetKind={datasetKind}
          loading={modalState.loading}
          error={modalState.error}
          matchedQuote={modalState.matchedQuote}
          onClose={() => setModalState((s) => ({ ...s, open: false }))}
        />
      )}
    </>
  );

  if (embedded) {
    return <div className="copilot-section-block">{inner}</div>;
  }

  return <section className="panel">{inner}</section>;
}
