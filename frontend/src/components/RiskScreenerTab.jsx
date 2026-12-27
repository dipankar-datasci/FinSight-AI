import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Play, ShieldAlert } from "lucide-react";
import {
  attachMemoItem,
  getScreeningRules,
  listMemos,
  runDisclosureScreening,
  runNumericScreening,
} from "../api";
import { formatValue } from "../format";
import { EvidenceDrawer } from "./EvidenceDrawer";

function statusTone(status) {
  switch (status) {
    case "pass":
      return "badge-success";
    case "flagged":
      return "badge-danger";
    case "review":
      return "badge-info";
    case "insufficient_evidence":
      return "badge-warning";
    case "error":
      return "badge-danger";
    default:
      return "badge-neutral";
  }
}

function statusLabel(status) {
  switch (status) {
    case "pass":
      return "Not Flagged";
    case "flagged":
      return "Flagged";
    case "review":
      return "Review";
    case "insufficient_evidence":
      return "Insufficient Evidence";
    case "error":
      return "Error";
    default:
      return "Not Evaluated";
  }
}

export default function RiskScreenerTab({ universe }) {
  const companies = universe?.companies || [];
  const allTickers = useMemo(() => companies.map((c) => c.ticker), [companies]);
  const allYears = useMemo(
    () => Array.from(new Set(companies.flatMap((c) => c.years.map((y) => y.year)))).sort(),
    [companies]
  );

  const [rulesMeta, setRulesMeta] = useState({ rule_version: "1.0.0", rules: [] });
  const [selectedTickers, setSelectedTickers] = useState([]);
  const [fiscalYear, setFiscalYear] = useState("");
  const [thresholds, setThresholds] = useState({ liquidity: "1.0", revenue_decline: "0.0" });

  const [numericRun, setNumericRun] = useState(null);
  const [disclosureCells, setDisclosureCells] = useState({});
  const [activeDrilldown, setActiveDrilldown] = useState(null);
  const [busyCell, setBusyCell] = useState("");
  const [loadingNumeric, setLoadingNumeric] = useState(false);
  const [error, setError] = useState("");

  const [memos, setMemos] = useState([]);
  const [memoMsg, setMemoMsg] = useState("");

  useEffect(() => {
    getScreeningRules()
      .then((res) => setRulesMeta(res))
      .catch((err) => setError(err.message || "Failed to load risk screening rules."));
    listMemos()
      .then((res) => setMemos(res.memos || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (allTickers.length && !selectedTickers.length) {
      setSelectedTickers(allTickers.slice(0, 5));
    }
    if (allYears.length && !fiscalYear) {
      setFiscalYear(String(allYears[allYears.length - 1]));
    }
  }, [allTickers, allYears, selectedTickers.length, fiscalYear]);

  const toggleTicker = (t) => {
    setSelectedTickers((prev) => {
      if (prev.includes(t)) return prev.length > 1 ? prev.filter((x) => x !== t) : prev;
      if (prev.length >= 5) return prev;
      return [...prev, t];
    });
  };

  const numericRules = rulesMeta.rules.filter((r) => r.kind === "numeric");
  const disclosureRules = rulesMeta.rules.filter((r) => r.kind === "disclosure");

  const handleRunNumeric = async (e) => {
    e?.preventDefault?.();
    if (!selectedTickers.length || !fiscalYear) return;
    setLoadingNumeric(true);
    setError("");
    setMemoMsg("");
    try {
      const parsedThresh = {};
      for (const r of numericRules) {
        const num = Number(thresholds[r.id]);
        if (!Number.isFinite(num)) throw new Error(`Invalid numeric threshold for ${r.label}.`);
        parsedThresh[r.id] = num;
      }
      const res = await runNumericScreening({
        tickers: selectedTickers,
        fiscal_year: Number(fiscalYear),
        thresholds: parsedThresh,
      });
      setNumericRun(res);
      setDisclosureCells({});
      setActiveDrilldown(null);
    } catch (err) {
      setError(err.message || "Numeric screening failed.");
    } finally {
      setLoadingNumeric(false);
    }
  };

  const handleEvaluateDisclosure = async (ticker, checkId) => {
    if (!fiscalYear || busyCell) return;
    const key = `${ticker}|${checkId}`;
    setBusyCell(key);
    setError("");
    setMemoMsg("");
    try {
      const res = await runDisclosureScreening({
        tickers: [ticker],
        fiscal_year: Number(fiscalYear),
        check_id: checkId,
      });
      const row = res.results?.[0];
      const cellData = { row, citations: res.citations || [], screening_id: res.screening_id, datasetKind: res.dataset_kind };
      setDisclosureCells((prev) => ({ ...prev, [key]: cellData }));
      setActiveDrilldown(cellData);
    } catch (err) {
      if (err.status === 429) {
        setError("Another disclosure check or query is currently running on CPU. Wait a moment and retry.");
      } else {
        setError(err.message || "Disclosure screening failed.");
      }
    } finally {
      setBusyCell("");
    }
  };

  const attachScreening = async (memoId, screeningId) => {
    if (!screeningId) return;
    setMemoMsg("");
    try {
      await attachMemoItem(memoId, { item_type: "screening_result", source_request_id: screeningId });
      setMemoMsg("Screening result attached to Research Memo.");
    } catch (err) {
      setMemoMsg(err.message || "Could not attach screening result (verify memo scope matches).");
    }
  };

  const shownTickers = numericRun?.tickers || selectedTickers;
  const shownYear = numericRun?.fiscal_year || fiscalYear;

  return (
    <div className="stack-lg">
      <section className="panel panel-compact">
        <div className="panel-head" style={{ marginBottom: "10px" }}>
          <div>
            <h3>Risk Screening Controls (Rules v{rulesMeta.rule_version})</h3>
            <span className="muted-copy">
              Research triage thresholds on {universe?.kind === "sec" ? "historical SEC records" : "snapshot records"} — not credit ratings or legal compliance certification.
            </span>
          </div>
        </div>

        <form onSubmit={handleRunNumeric} className="controls-bar">
          <div className="controls-group">
            <span className="field-label">Companies (1–5)</span>
            <div className="chip-wrap">
              {companies.map((c) => (
                <button
                  key={c.ticker}
                  type="button"
                  className={`scope-chip ${selectedTickers.includes(c.ticker) ? "scope-chip-active" : ""}`}
                  onClick={() => toggleTicker(c.ticker)}
                >
                  {c.ticker}
                </button>
              ))}
            </div>
          </div>

          <div className="controls-group">
            <label htmlFor="screen-fy" className="field-label">Fiscal Year</label>
            <select id="screen-fy" className="select-input" value={fiscalYear} onChange={(e) => setFiscalYear(e.target.value)}>
              {allYears.map((yr) => (
                <option key={yr} value={yr}>FY{yr}</option>
              ))}
            </select>
          </div>

          {numericRules.map((r) => (
            <div key={r.id} className="controls-group" style={{ width: "160px" }}>
              <label htmlFor={`thresh-${r.id}`} className="field-label">
                {r.id === "liquidity" ? "Current Ratio <" : "Rev Growth % <"}
              </label>
              <input
                id={`thresh-${r.id}`}
                type="number"
                step="0.1"
                className="text-input"
                value={thresholds[r.id] ?? String(r.default_threshold)}
                onChange={(e) => setThresholds((prev) => ({ ...prev, [r.id]: e.target.value }))}
              />
            </div>
          ))}

          <div className="align-end">
            <button type="submit" className="btn btn-primary" disabled={loadingNumeric || !selectedTickers.length}>
              <Play size={13} />
              {loadingNumeric ? "Screening..." : "Run Numeric Screen"}
            </button>
          </div>
        </form>
      </section>

      {error && <div className="alert alert-danger">{error}</div>}
      {memoMsg && <div className="alert alert-info">{memoMsg}</div>}

      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>Screening Matrix ({shownYear ? `FY${shownYear}` : "—"})</h3>
            <span className="muted-copy">
              Numeric checks evaluate across all selected companies; Item 1A disclosure checks run per cell.
            </span>
          </div>
          {numericRun?.screening_id && memos.length > 0 && (
            <select
              aria-label="Attach numeric screening to memo"
              className="select-input"
              style={{ maxWidth: "250px" }}
              defaultValue=""
              onChange={(e) => {
                if (e.target.value) attachScreening(e.target.value, numericRun.screening_id);
                e.target.value = "";
              }}
            >
              <option value="">Attach numeric screen to Memo...</option>
              {memos.map((m) => {
                const okScope =
                  (numericRun.tickers || []).every((tk) => (m.scope?.tickers || []).includes(tk)) &&
                  (m.scope?.fiscal_years || []).includes(numericRun.fiscal_year);
                return (
                  <option key={m.id} value={m.id} disabled={!okScope}>
                    {m.title} ({(m.scope?.tickers || []).join(", ")}) {!okScope ? "· Scope mismatch" : ""}
                  </option>
                );
              })}
            </select>
          )}
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Company</th>
                {numericRules.map((r) => (
                  <th key={r.id}>{r.label}</th>
                ))}
                {disclosureRules.map((r) => (
                  <th key={r.id}>{r.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shownTickers.map((t) => (
                <tr key={t}>
                  <td><span className="pill pill-dark">{t}</span></td>
                  {numericRules.map((r) => {
                    const row = (numericRun?.results || []).find((x) => x.ticker === t && x.check_id === r.id);
                    if (!row) {
                      return <td key={r.id}><span className="badge badge-neutral">Not Evaluated</span></td>;
                    }
                    return (
                      <td key={r.id} title={row.reason || `Threshold ${row.threshold_label}`}>
                        <div className="inline-pills">
                          <span className={`badge ${statusTone(row.status)}`}>
                            {row.status === "pass" ? <CheckCircle2 size={11} /> : row.status === "flagged" ? <ShieldAlert size={11} /> : <AlertTriangle size={11} />}
                            {statusLabel(row.status)}
                          </span>
                          <span className="mono muted-copy">
                            {row.observed_value !== null && row.observed_value !== undefined
                              ? formatValue(row.observed_value, row.unit)
                              : "N/A"}
                            {row.threshold_label ? ` (${row.threshold_label})` : ""}
                          </span>
                        </div>
                      </td>
                    );
                  })}
                  {disclosureRules.map((r) => {
                    const key = `${t}|${r.id}`;
                    const cell = disclosureCells[key];
                    const isBusy = busyCell === key;
                    return (
                      <td key={r.id}>
                        <div className="inline-pills">
                          {cell ? (
                            <button
                              type="button"
                              className={`badge ${statusTone(cell.row?.status)}`}
                              style={{ border: 0, cursor: "pointer" }}
                              onClick={() => setActiveDrilldown(cell)}
                              title="Inspect supporting filing excerpts"
                            >
                              {statusLabel(cell.row?.status)} ({cell.row?.claims?.length || 0})
                            </button>
                          ) : (
                            <span className="badge badge-neutral">Not Evaluated</span>
                          )}
                          <button
                            type="button"
                            className="text-btn"
                            disabled={Boolean(busyCell)}
                            onClick={() => handleEvaluateDisclosure(t, r.id)}
                          >
                            {isBusy ? "Checking..." : cell ? "Re-run" : "Evaluate"}
                          </button>
                        </div>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {activeDrilldown && (
        <div className="stack-md">
          <section className="panel">
            <div className="panel-head">
              <div>
                <h3>
                  Disclosure Review: {activeDrilldown.row?.ticker} FY{activeDrilldown.row?.fiscal_year} ·{" "}
                  {rulesMeta.rules.find((r) => r.id === activeDrilldown.row?.check_id)?.label}
                </h3>
                <span className="muted-copy">
                  Status: <strong>{statusLabel(activeDrilldown.row?.status)}</strong> — qualitative excerpts require analyst review.
                </span>
              </div>
              {activeDrilldown.screening_id && memos.length > 0 && (
                <select
                  aria-label="Attach disclosure drilldown to memo"
                  className="select-input"
                  style={{ maxWidth: "240px" }}
                  defaultValue=""
                  onChange={(e) => {
                    if (e.target.value) attachScreening(e.target.value, activeDrilldown.screening_id);
                    e.target.value = "";
                  }}
                >
                  <option value="">Save review to Memo...</option>
                  {memos.map((m) => (
                    <option key={m.id} value={m.id}>{m.title}</option>
                  ))}
                </select>
              )}
            </div>

            {activeDrilldown.row?.claims?.length > 0 ? (
              <div className="claims-list">
                {activeDrilldown.row.claims.map((cl, idx) => (
                  <div key={idx} className="claim-item">
                    <div className="claim-meta">
                      <span className="pill pill-dark">{cl.ticker}</span>
                      <span className="pill">FY{cl.fiscal_year}</span>
                    </div>
                    <blockquote>“{cl.text}”</blockquote>
                  </div>
                ))}
              </div>
            ) : (
              <div className="alert alert-warning">
                {(activeDrilldown.row?.missing || []).join(" · ") || "No matching disclosure excerpts found."}
              </div>
            )}
          </section>

          <EvidenceDrawer
            datasetKind={activeDrilldown.datasetKind}
            citations={activeDrilldown.citations || []}
            claims={activeDrilldown.row?.claims || []}
            title="Disclosure Citations"
          />
        </div>
      )}
    </div>
  );
}
