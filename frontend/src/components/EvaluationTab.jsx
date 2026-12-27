import { datasetLabel, datasetNotice } from "../provenance";
import React, { useEffect, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import { getEvaluations } from "../api";
import { formatLatency, formatPct } from "../format";

import { challengeComparison, labelForReport } from "../evaluationReports";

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
  const [showFailureLog, setShowFailureLog] = useState(true);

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
    return (
      <section className="panel loading-panel">
        <div className="spinner" aria-hidden="true" />
        <span>Loading benchmark reports...</span>
      </section>
    );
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
  const strictScoring = cfg.scoring_version === "strict-v2";
  const challenge = challengeComparison(history, payload?.active_snapshot, payload?.active_kind);
  const benchmarkRole = {
    development: "Development regression",
    frozen_challenge: "Frozen challenge (declared)",
    synthetic_fixture: "Synthetic fixture",
    draft: "Draft labels",
  }[cfg.benchmark_role] || "Historical / unclassified";

  return (
    <div className="stack-lg">
      <section className="panel panel-compact controls-bar" style={{ alignItems: "center" }}>
        <div>
          <h3>Evaluation Reports</h3>
          <span className="muted-copy">
            Measured results on the selected benchmark; not a guarantee on unseen questions.
          </span>
        </div>
        {history.length > 0 && (
          <div className="controls-group evaluation-report-picker">
            <label htmlFor="report-select" className="field-label">Selected report</label>
            <select
              id="report-select"
              className="select-input"
              value={selectedReportId || payload?.report_id || ""}
              onChange={(e) => setSelectedReportId(e.target.value)}
            >
              {history.map((h) => (
                <option key={h.id} value={h.id}>
                  {labelForReport(h.id)} · [{datasetLabel(h.dataset_kind)}] · {h.snapshot}{h.is_archived ? " · archived" : ""}
                </option>
              ))}
            </select>
          </div>
        )}
      </section>

      {challenge && (
        <section className="panel panel-compact">
          <div className="panel-head">
            <h3>Frozen Challenge and Regression</h3>
          </div>
          <div className="evaluation-comparison-grid">
            {[
              ["Initial frozen challenge", challenge.initial],
              ["After refinement (regression)", challenge.regression],
            ].map(([label, report]) => (
              <button key={report.id} type="button"
                className="evaluation-result-option"
                aria-pressed={payload?.report_id === report.id}
                onClick={() => setSelectedReportId(report.id)}>
                <span className="kpi-label">{label}</span>
                <strong className="kpi-value">{formatPct(report.task_success)}</strong>
                <span className="kpi-sub">{Math.round(report.task_success * report.n)} / {report.n} tasks passed</span>
              </button>
            ))}
          </div>
          <p className="muted-copy evaluation-comparison-note">
            Same {challenge.initial.n} questions and scoring method. The first run was frozen before testing; the later regression followed fixes and is not an unseen evaluation.
          </p>
        </section>
      )}

      {!payload?.available && (
        <section className="alert alert-warning">{payload?.message || "No verification report available."}</section>
      )}

      {payload?.available && payload?.snapshot_match === false && (
        <section className="alert alert-warning">
          <strong>Dataset Provenance Notice:</strong> Report ran on snapshot <code>{cfg.snapshot}</code> ({cfg.dataset_kind}),
          whereas active UI snapshot is <code>{payload.active_snapshot}</code> ({payload.active_kind}).
        </section>
      )}

      {payload?.available && cfg.dataset_kind !== "sec" && (
        <section className="alert alert-warning"><strong>{datasetLabel(cfg.dataset_kind)}:</strong> {datasetNotice(cfg.dataset_kind)} Benchmark scores measure this dataset only.</section>
      )}
      {payload?.available && !strictScoring && (
        <section className="alert alert-warning">
          Historical scoring: this report predates strict scope and source checks. Its task-success rate is not directly comparable with strict-v2 results.
        </section>
      )}
      {payload?.available && cfg.benchmark_role === "draft" && (
        <section className="alert alert-warning">Draft labels have not been fully reviewed; do not treat this as validated performance.</section>
      )}
      {payload?.available && agentic && (
        <>
          <section className="kpi-grid">
            <div className="kpi-card">
              <span className="kpi-label">Benchmark Coverage</span>
              <strong className="kpi-value">{agentic.n} Cases</strong>
              <span className="kpi-sub">{benchmarkRole} · {cfg.snapshot || "—"}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Expected Numeric Cells</span>
              <strong className="kpi-value">{formatPct(agentic.numeric_accuracy)}</strong>
              <span className="kpi-sub">{agentic.numeric_fields} evaluated financial &amp; ratio cells</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Retrieval MRR</span>
              <strong className="kpi-value">{agentic.mrr_over_narrative_queries?.toFixed(3) ?? "—"}</strong>
              <span className="kpi-sub">Mean reciprocal rank across narratives</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Latency (Median / p95)</span>
              <strong className="kpi-value">
                {formatLatency(agentic.median_latency_ms)} / {formatLatency(agentic.p95_latency_ms)}
              </strong>
              <span className="kpi-sub">Code hash {cfg.code_sha256 ? cfg.code_sha256.slice(0, 8) : "—"}</span>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head">
              <h3>Benchmark Performance Dimensions</h3>
              <span className="muted-count">{labelForReport(payload.report_id)}</span>
            </div>
            <div className="meter-grid">
              <AccuracyMeter label="Overall Task Success" value={agentic.task_success} />
              <AccuracyMeter label="Status / Abstention Accuracy" value={agentic.status_accuracy} />
              <AccuracyMeter label="Expected Numeric Cell Accuracy" value={agentic.numeric_accuracy} />
              <AccuracyMeter label="Citation ID Reference Validity" value={agentic.citation_id_validity} />
              {strictScoring && <>
                <AccuracyMeter label="Numeric Output Precision" value={agentic.numeric_precision} />
                <AccuracyMeter label="Numeric Scope Accuracy" value={agentic.numeric_scope_accuracy} />
                <AccuracyMeter label="Snapshot Citation Validity" value={agentic.citation_source_validity} />
                <AccuracyMeter label="Answer Item Grounding" value={agentic.item_grounding_rate} />
              </>}
              <AccuracyMeter label="Expected Passage Retrieval Recall" value={agentic.retrieval_passage_recall} />
              <AccuracyMeter label="Expected Passage Coverage" value={agentic.gold_passage_coverage} />
            </div>
          </section>

          {byFamily.length > 0 && (
            <section className="panel">
              <div className="panel-head">
                <h3>Results by Query Category</h3>
                <span className="muted-count">{byFamily.length} categories</span>
              </div>
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Query Category</th>
                      <th className="num">Cases</th>
                      <th className="num">Task Success</th>
                      <th className="num">Status Acc.</th>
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

      {payload?.failure_analysis && (
        <section className="panel panel-compact">
          <button
            type="button"
            className="disclosure-toggle-bar"
            onClick={() => setShowFailureLog((v) => !v)}
          >
            <div>
              <h3>Failure Diagnostics</h3>
              <span className="muted-copy">Transparent log of unresolved or degraded benchmark cases</span>
            </div>
            <span className="muted-copy" style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
              {showFailureLog ? "Hide" : "Show"}
              {showFailureLog ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
            </span>
          </button>
          {showFailureLog && (
            <pre className="trace-pre" style={{ marginTop: "12px" }}>{payload.failure_analysis.trim()}</pre>
          )}
        </section>
      )}

      {routing.length > 0 && (
        <section className="panel">
          <div className="panel-head">
            <div>
              <h3>Scope &amp; Safety Guardrails</h3>
              <span className="muted-copy">
                Routing-only results. Unsafe-ready counts are incorrect routing decisions, not executed queries.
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
                  <th className="num">Unsafe Ready</th>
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
