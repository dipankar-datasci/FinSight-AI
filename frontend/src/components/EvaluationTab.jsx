import React, { useEffect, useState } from "react";
import { getEvaluations } from "../api";
import { formatLatency, formatPct } from "../format";

const REPORT_LABELS = {
  sec_five_benchmark_qwen_v2: "5-Company SEC Benchmark (Current)",
  sec_five_benchmark_qwen_v1: "5-Company SEC Benchmark (Initial)",
  sec_test_semantic_v2_qwen: "3-Company Held-Out Evaluation (Hybrid)",
  sec_test_qwen3b_lexical_v2: "3-Company Held-Out Evaluation (Baseline)",
  sec_test_rules_lexical_v2: "3-Company Held-Out Evaluation (Deterministic)",
  sec_dev_rules_agentic_lexical: "3-Company Development Suite (Deterministic)",
  route_generalization_unified_qwen_v2: "Unseen Query Generalization (Current)",
  route_generalization_semantic_qwen: "Unseen Query Generalization (Pre-Audit)",
  route_generalization_qwen_v2: "Unseen Query Generalization (LLM-Only)",
  route_dev_unified_qwen: "Development Routing Suite (Current)",
  route_challenge_unified_qwen: "Challenge Routing Suite (Current)",
};

function labelForReport(id) {
  return REPORT_LABELS[id] || id.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function AccuracyMeter({ label, value }) {
  const pct = value !== null && value !== undefined ? Math.max(0, Math.min(100, Number(value) * 100)) : 0;
  return (
    <div className="meter-card">
      <div className="meter-head">
        <span>{label}</span>
        <strong className="mono">{formatPct(value)}</strong>
      </div>
      <div className="meter-track">
        <div className="meter-fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default function EvaluationTab() {
  const [selectedReportId, setSelectedReportId] = useState("");
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showRoutingHistory, setShowRoutingHistory] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    getEvaluations(selectedReportId)
      .then((res) => {
        if (!cancelled) setPayload(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Failed to load governance metrics.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedReportId]);

  if (loading && !payload) {
    return <section className="panel">Loading verified quality assurance benchmarks...</section>;
  }
  if (error) {
    return <section className="alert alert-danger">{error}</section>;
  }

  const metrics = payload?.metrics || {};
  const modes = Object.entries(metrics);
  const agentic = metrics.agentic || (modes[0]?.[1] ?? null);
  const byFamily = agentic?.by_family ? Object.entries(agentic.by_family) : [];
  const history = payload?.history || [];
  const routing = payload?.routing_benchmarks || [];
  const cfg = payload?.config || {};

  return (
    <div className="stack-lg">
      <section className="panel controls-bar">
        <div>
          <h3>Platform Accuracy &amp; Quality Assurance</h3>
          <p className="muted-copy">
            Verified accuracy, numerical grounding, and scope-safety benchmarks measured on SEC filing datasets.
          </p>
        </div>
        {history.length > 0 && (
          <div className="controls-group">
            <label htmlFor="report-select" className="field-label">Audit Report</label>
            <select
              id="report-select"
              className="select-input"
              value={selectedReportId || payload?.report_id || ""}
              onChange={(e) => setSelectedReportId(e.target.value)}
            >
              {history.map((h) => (
                <option key={h.id} value={h.id}>
                  {labelForReport(h.id)}
                </option>
              ))}
            </select>
          </div>
        )}
      </section>

      {!payload?.available && (
        <section className="alert alert-warning">{payload?.message || "No verification report available."}</section>
      )}

      {payload?.available && agentic && (
        <>
          <section className="kpi-grid">
            <div className="kpi-card">
              <span className="kpi-label">End-to-End Task Success</span>
              <strong className="kpi-value">{formatPct(agentic.task_success)}</strong>
              <span className="kpi-sub">Evaluated across {agentic.n} benchmark cases</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Financial Arithmetic Accuracy</span>
              <strong className="kpi-value">{formatPct(agentic.numeric_accuracy)}</strong>
              <span className="kpi-sub">{agentic.numeric_fields} audited XBRL &amp; ratio cells</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Citation &amp; Passage Recall</span>
              <strong className="kpi-value">
                {formatPct(agentic.citation_id_validity)} · {formatPct(agentic.retrieval_passage_recall)}
              </strong>
              <span className="kpi-sub">Mean Reciprocal Rank: {agentic.mrr_over_narrative_queries?.toFixed(3) ?? "—"}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Median Response Time</span>
              <strong className="kpi-value">{formatLatency(agentic.median_latency_ms)}</strong>
              <span className="kpi-sub">Dataset: {cfg.snapshot || "—"}</span>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head">
              <h3>Quality Assurance Metrics</h3>
              <span className="muted-count">{labelForReport(payload.report_id)}</span>
            </div>
            <div className="meter-grid">
              <AccuracyMeter label="Overall Task Completion" value={agentic.task_success} />
              <AccuracyMeter label="Scope & Abstention Accuracy" value={agentic.status_accuracy} />
              <AccuracyMeter label="Financial Arithmetic Accuracy" value={agentic.numeric_accuracy} />
              <AccuracyMeter label="Citation Lineage Validity" value={agentic.citation_id_validity} />
              <AccuracyMeter label="Relevant Passage Recall" value={agentic.retrieval_passage_recall} />
              <AccuracyMeter label="Gold Evidence Coverage" value={agentic.gold_passage_coverage} />
            </div>
          </section>

          {byFamily.length > 0 && (
            <section className="panel">
              <div className="panel-head">
                <h3>Accuracy by Query Category</h3>
                <span className="muted-count">{byFamily.length} analytical categories</span>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Query Category</th>
                      <th className="num">Cases</th>
                      <th className="num">Task Success</th>
                      <th className="num">Scope Acc.</th>
                      <th className="num">Numeric Acc.</th>
                      <th className="num">Passage Recall</th>
                      <th className="num">MRR</th>
                      <th className="num">Median Time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byFamily.map(([fam, m]) => (
                      <tr key={fam}>
                        <td><strong>{fam.replace("_", " ").replace(/\b\w/g, (c) => c.toUpperCase())}</strong></td>
                        <td className="num mono">{m.n}</td>
                        <td className="num mono">{formatPct(m.task_success)}</td>
                        <td className="num mono">{formatPct(m.status_accuracy)}</td>
                        <td className="num mono">{formatPct(m.numeric_accuracy)}</td>
                        <td className="num mono">{formatPct(m.retrieval_passage_recall)}</td>
                        <td className="num mono">{m.mrr_over_narrative_queries?.toFixed(3) ?? "—"}</td>
                        <td className="num mono">{formatLatency(m.median_latency_ms)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}

      {routing.length > 0 && (
        <section className="panel">
          <div className="panel-head">
            <div>
              <h3>Scope &amp; Safety Guardrails</h3>
              <span className="muted-copy">
                Measures unseen query routing accuracy and verifies zero unsafe executions on out-of-scope questions.
              </span>
            </div>
            <button type="button" className="text-btn" onClick={() => setShowRoutingHistory((v) => !v)}>
              {showRoutingHistory ? "Show latest benchmarks" : `Show all ${routing.length} runs`}
            </button>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Benchmark Suite</th>
                  <th>Router</th>
                  <th>Engine</th>
                  <th className="num">Cases</th>
                  <th className="num">Routing Accuracy</th>
                  <th className="num">Metric Match</th>
                  <th className="num">Unsafe Executions</th>
                  <th className="num">Median Latency</th>
                </tr>
              </thead>
              <tbody>
                {(showRoutingHistory ? routing : routing.slice(-6).reverse()).map((r) => (
                  <tr key={r.id}>
                    <td><strong>{labelForReport(r.id)}</strong></td>
                    <td><span className="pill">{r.router}</span></td>
                    <td>{r.backend}</td>
                    <td className="num mono">{r.n}</td>
                    <td className="num mono"><strong>{formatPct(r.routing_success)}</strong></td>
                    <td className="num mono">{formatPct(r.metric_set_accuracy)}</td>
                    <td className="num mono">
                      <span className={`pill ${r.unsafe_ready_count === 0 ? "pill-success" : "pill-warn"}`}>
                        {r.unsafe_ready_count}
                      </span>
                    </td>
                    <td className="num mono">{formatLatency(r.median_routing_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
