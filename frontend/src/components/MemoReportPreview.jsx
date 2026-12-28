import { datasetLabel, datasetNotice, hasSecSource } from "../provenance";
import React from "react";
import { Download, Printer } from "lucide-react";
import { memoMarkdownUrl } from "../api";
import { formatExactValue, formatMetricLabel, formatValue } from "../format";
import { ComparisonBarChart, MultiYearLineChart } from "./Charts";

const TEMPLATE_NAMES = {
  company_brief: "Company Research Brief",
  peer_comparison: "Peer Comparison Brief",
};

export default function MemoReportPreview({ memo }) {
  if (!memo) return null;

  const scope = memo.scope || {};
  const tickers = scope.tickers || [];
  const years = scope.fiscal_years || [];
  const periodEnds = scope.period_ends || [];
  const items = memo.items || [];
  const citations = memo.citations || [];

  const analyticsItems = items.filter((it) => it.item_type === "analytics_snapshot");
  const queryItems = items.filter((it) => it.item_type === "query_result");
  const screeningItems = items.filter((it) => it.item_type === "screening_result");

  const primaryRows = analyticsItems[0]?.payload?.rows || [];
  const primaryCalcs = analyticsItems.flatMap((it) => it.payload?.calculations || []);
  const hasChartMetric = (m) => primaryRows.some((r) => r.metric === m && r.status === "ok");

  return (
    <article className="memo-report-sheet">
      <div className="memo-report-actions no-print">
        <span className="muted-copy">Frozen evidence snapshot — zero additional LLM calls on export.</span>
        <div className="inline-pills">
          <a className="btn btn-secondary btn-sm" href={memoMarkdownUrl(memo.id)} download={`finsight-memo-${memo.id}.md`}>
            <Download size={13} />
            Markdown (.md)
          </a>
          <button type="button" className="btn btn-primary btn-sm" onClick={() => window.print()}>
            <Printer size={13} />
            Export PDF
          </button>
        </div>
      </div>

      {memo.is_historical_snapshot && (
        <div className="alert alert-warning">
          <strong>Historical Snapshot Report:</strong> Generated on snapshot{" "}
          <code>{memo.snapshot_id}</code> ({memo.dataset_kind}, fingerprint <code>{memo.snapshot_fingerprint}</code>).
        </div>
      )}

      {memo.dataset_kind !== "sec" && (
        <div className="alert alert-warning"><strong>{datasetLabel(memo.dataset_kind)}:</strong> {datasetNotice(memo.dataset_kind)}</div>
      )}
      <header className="report-cover-header">
        <div>
          <span className="eyebrow">{TEMPLATE_NAMES[memo.template] || memo.template}</span>
          <h2>{memo.title}</h2>
          <p className="muted-copy">
            Snapshot: <code>{memo.snapshot_id}</code> ({memo.dataset_kind}) · Fingerprint:{" "}
            <code>{memo.snapshot_fingerprint}</code> · Updated: {new Date(memo.updated_at).toLocaleString()}
          </p>
        </div>
        {memo.tags?.length > 0 && (
          <div className="inline-pills">
            {memo.tags.map((t) => (
              <span key={t} className="pill pill-blue">{t}</span>
            ))}
          </div>
        )}
      </header>

      <section className="report-section">
        <h3>1. Scope &amp; Fiscal Period Alignment</h3>
        <p className="muted-copy" style={{ marginBottom: "8px" }}>
          Companies: <strong>{tickers.join(", ")}</strong> · Fiscal Years:{" "}
          <strong>{years.map((y) => `FY${y}`).join(", ")}</strong>
        </p>
        {periodEnds.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Ticker</th>
                  <th>Company</th>
                  <th>Fiscal Year</th>
                  <th>Period End</th>
                  <th>{memo.dataset_kind === "sec" ? "Accession" : "Document ID"}</th>
                </tr>
              </thead>
              <tbody>
                {periodEnds.map((p) => (
                  <tr key={`${p.ticker}-${p.fiscal_year}`}>
                    <td><span className="pill pill-dark">{p.ticker}</span></td>
                    <td>{p.company || "—"}</td>
                    <td>FY{p.fiscal_year}</td>
                    <td className="mono">{p.period_end || "—"}</td>
                    <td className="mono">{p.doc_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="report-section">
        <h3>2. Financial Statements &amp; Ratios</h3>
        {primaryRows.length > 0 ? (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Company</th>
                  <th>FY</th>
                  <th>Metric</th>
                  <th className="num">Value</th>
                  <th>Unit</th>
                  <th>Period End</th>
                </tr>
              </thead>
              <tbody>
                {primaryRows.map((r, idx) => (
                  <tr key={`${r.ticker}-${r.fiscal_year}-${r.metric}-${idx}`}>
                    <td><span className="pill pill-dark">{r.ticker}</span></td>
                    <td>FY{r.fiscal_year}</td>
                    <td>{formatMetricLabel(r.metric)}</td>
                    <td className="num mono" title={formatExactValue(r.value, r.unit)}>
                      {r.status === "ok" ? formatValue(r.value, r.unit) : "N/A"}
                    </td>
                    <td>{r.unit}</td>
                    <td className="mono">{r.period_end || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="muted-copy">No financial statements attached.</p>
        )}

        {primaryCalcs.length > 0 && (
          <div className="calc-grid" style={{ marginTop: "12px" }}>
            {primaryCalcs.map((c) => (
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

      {(hasChartMetric("revenue") || hasChartMetric("operating_margin_pct")) && (
        <section className="report-section">
          <h3>3. Financial Charts</h3>
          <div className="two-col">
            {hasChartMetric("revenue") && (
              <div className="panel">
                <div className="panel-head"><h4>Revenue Trend</h4></div>
                <MultiYearLineChart rows={primaryRows} tickers={tickers} years={years} metric="revenue" />
              </div>
            )}
            {hasChartMetric("operating_margin_pct") && (
              <div className="panel">
                <div className="panel-head"><h4>Operating Margin (%)</h4></div>
                <ComparisonBarChart rows={primaryRows} tickers={tickers} years={years} metric="operating_margin_pct" />
              </div>
            )}
          </div>
        </section>
      )}

      <section className="report-section">
        <h3>4. Evidence-Linked Research Excerpts</h3>
        {queryItems.length === 0 ? (
          <p className="muted-copy">No qualitative filing queries attached to this memo yet.</p>
        ) : (
          <div className="stack-md">
            {queryItems.map((it, idx) => {
              const p = it.payload || {};
              return (
                <div key={it.id} className="panel">
                  <div className="panel-head">
                    <strong>Finding {idx + 1}: {p.question || `Request ${it.source_request_id}`}</strong>
                    <span className="pill">{p.status}</span>
                  </div>
                  {p.claims?.map((cl, cidx) => (
                    <div key={cidx} className="quote-box" style={{ marginBottom: "8px" }}>
                      <div className="quote-meta">{cl.ticker} · FY{cl.fiscal_year} · Evidence: {(cl.evidence_ids || []).join(", ")}</div>
                      <blockquote>“{cl.text}”</blockquote>
                    </div>
                  ))}
                  {p.risk_comparison?.map((rc, ridx) => (
                    <div key={ridx} className="muted-copy">
                      <strong>Disclosure Excerpt Comparison ({rc.ticker}):</strong> {rc.assessment} — {rc.qualification}
                    </div>
                  ))}
                  {p.missing?.length > 0 && (
                    <div className="alert alert-warning" style={{ marginTop: "8px" }}>
                      {p.missing.join(" · ")}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {screeningItems.length > 0 && (
        <section className="report-section">
          <h3>5. Financial Screening &amp; Disclosure Review</h3>
          {screeningItems.map((it, idx) => {
            const p = it.payload || {};
            return (
              <div key={it.id} className="table-wrap" style={{ marginBottom: "10px" }}>
                <p className="muted-copy" style={{ marginBottom: "6px" }}>
                  Screening Run {idx + 1} · Rule version {p.rule_version || "1"}
                </p>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Company</th>
                      <th>FY</th>
                      <th>Check</th>
                      <th>Status</th>
                      <th>Observed</th>
                      <th>Threshold / Scope</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(p.results || []).map((row, ridx) => (
                      <tr key={ridx}>
                        <td><span className="pill pill-dark">{row.ticker}</span></td>
                        <td>FY{row.fiscal_year}</td>
                        <td>{row.check_id}</td>
                        <td><span className="pill">{row.status}</span></td>
                        <td className="mono">{row.observed_value ?? "N/A"} {row.unit || ""}</td>
                        <td>{row.threshold_label || "Qualitative review"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          })}
        </section>
      )}

      <section className="report-section">
        <h3>{screeningItems.length > 0 ? "6" : "5"}. Analyst Notes (Author Commentary)</h3>
        <div className="analyst-notes-box">
          {memo.notes?.trim() ? memo.notes : "No analyst commentary recorded."}
        </div>
      </section>

      <section className="report-section">
        <h3>{screeningItems.length > 0 ? "7" : "6"}. Limitations &amp; Source References Appendix</h3>
        <p className="muted-copy" style={{ marginBottom: "10px" }}>
          {datasetNotice(memo.dataset_kind)} Research support, not investment advice or legal compliance certification. Fiscal years end on issuer-specific dates.
        </p>
        {citations.length > 0 ? (
          <ul className="appendix-list">
            {citations.map((c) => (
              <li key={c.id} className="mono">
                <code>{c.id}</code> · {c.ticker} FY{c.fiscal_year} ({c.kind}) — {c.locator || c.section || "Source record"}{" "}
                {hasSecSource(memo.dataset_kind, c.source_url) && (
                  <a href={c.source_url} target="_blank" rel="noreferrer">{c.source_url}</a>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted-copy">No source citations attached.</p>
        )}
      </section>
    </article>
  );
}
