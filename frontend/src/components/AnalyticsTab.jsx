import React, { useEffect, useMemo, useState } from "react";
import { getAnalytics } from "../api";
import { downloadRowsCsv, formatExactValue, formatMetricLabel, formatValue } from "../format";
import { ComparisonBarChart, MultiYearLineChart } from "./Charts";

const ANALYTICS_METRICS = [
  "revenue",
  "operating_income",
  "net_income",
  "operating_margin_pct",
  "net_margin_pct",
  "revenue_growth_pct",
  "current_ratio",
  "operating_cash_flow",
  "operating_cash_flow_margin_pct",
  "assets",
  "total_liabilities",
  "cash_and_equivalents",
];

export default function AnalyticsTab({ universe }) {
  const companies = universe?.companies || [];
  const allTickers = useMemo(() => companies.map((c) => c.ticker), [companies]);

  const [selectedTickers, setSelectedTickers] = useState([]);
  const [selectedYears, setSelectedYears] = useState([]);
  const [chartMetric, setChartMetric] = useState("revenue");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (allTickers.length && !selectedTickers.length) {
      setSelectedTickers(allTickers.slice(0, 5));
    }
  }, [allTickers, selectedTickers.length]);

  useEffect(() => {
    if (!selectedTickers.length) return;
    let cancelled = false;
    setLoading(true);
    setError("");
    getAnalytics(selectedTickers, ANALYTICS_METRICS)
      .then((res) => {
        if (!cancelled) {
          setData(res);
          if (!selectedYears.length && res.years?.length) {
            setSelectedYears(res.years);
          }
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Failed to load financial data.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedTickers]);

  const toggleTicker = (t) => {
    setSelectedTickers((prev) => {
      if (prev.includes(t)) {
        return prev.length > 1 ? prev.filter((x) => x !== t) : prev;
      }
      if (prev.length >= 5) return prev;
      return [...prev, t];
    });
  };

  const toggleYear = (yr) => {
    setSelectedYears((prev) => {
      if (prev.includes(yr)) {
        return prev.length > 1 ? prev.filter((y) => y !== yr) : prev;
      }
      return [...prev, yr].sort();
    });
  };

  const availableYears = data?.years || [];
  const activeYears = selectedYears.length ? availableYears.filter((y) => selectedYears.includes(y)) : availableYears;
  const rows = (data?.rows || []).filter((r) => activeYears.includes(r.fiscal_year));
  const tickers = data?.tickers || selectedTickers;
  const calculations = (data?.calculations || []).filter((c) => activeYears.includes(c.fiscal_year));

  const latestYr = activeYears[activeYears.length - 1];
  const latestSeries = rows.filter(
    (r) => r.metric === chartMetric && r.fiscal_year === latestYr && r.status === "ok" && r.value !== null
  );
  const sortedSeries = [...latestSeries].sort((a, b) => Number(b.value) - Number(a.value));
  const leader = sortedSeries[0];
  const avgVal =
    latestSeries.length > 0
      ? latestSeries.reduce((acc, r) => acc + Number(r.value), 0) / latestSeries.length
      : null;

  return (
    <div className="stack-lg">
      <section className="panel controls-bar">
        <div className="controls-group">
          <span className="field-label">Peer Group (1–5 Companies)</span>
          <div className="chip-wrap">
            {companies.map((c) => {
              const active = selectedTickers.includes(c.ticker);
              return (
                <button
                  key={c.ticker}
                  type="button"
                  className={`scope-chip ${active ? "scope-chip-active" : ""}`}
                  onClick={() => toggleTicker(c.ticker)}
                >
                  {c.ticker}
                </button>
              );
            })}
          </div>
        </div>

        <div className="controls-group">
          <span className="field-label">Fiscal Years</span>
          <div className="chip-wrap">
            {availableYears.map((yr) => {
              const active = activeYears.includes(yr);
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

        <div className="controls-group">
          <label htmlFor="analytics-metric" className="field-label">Metric</label>
          <select
            id="analytics-metric"
            className="select-input"
            value={chartMetric}
            onChange={(e) => setChartMetric(e.target.value)}
          >
            {ANALYTICS_METRICS.map((m) => (
              <option key={m} value={m}>{formatMetricLabel(m)}</option>
            ))}
          </select>
        </div>

        <div className="controls-group align-end">
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!rows.length}
            onClick={() => downloadRowsCsv(rows, `finsight-comparables-${latestYr || "all"}.csv`)}
          >
            Export CSV
          </button>
        </div>
      </section>

      {error && <div className="alert alert-danger">{error}</div>}
      {loading && <div className="panel">Loading SEC XBRL financial statements and ratios...</div>}

      {!loading && data && (
        <>
          <section className="kpi-grid">
            <div className="kpi-card">
              <span className="kpi-label">Selected Metric</span>
              <strong className="kpi-value">{formatMetricLabel(chartMetric)}</strong>
              <span className="kpi-sub">Most recent period: FY{latestYr}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Peer High (FY{latestYr})</span>
              <strong className="kpi-value">
                {leader ? `${leader.ticker} · ${formatValue(leader.value, leader.unit)}` : "—"}
              </strong>
              <span className="kpi-sub">{leader ? formatExactValue(leader.value, leader.unit) : "Unavailable"}</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Peer Average (FY{latestYr})</span>
              <strong className="kpi-value">
                {avgVal !== null ? formatValue(avgVal, leader?.unit || "USD") : "—"}
              </strong>
              <span className="kpi-sub">Across {latestSeries.length} reporting companies</span>
            </div>
            <div className="kpi-card">
              <span className="kpi-label">Reported Observations</span>
              <strong className="kpi-value">{rows.filter((r) => r.status === "ok").length} Line Items</strong>
              <span className="kpi-sub">{calculations.length} calculated ratio formulas</span>
            </div>
          </section>

          <div className="two-col">
            <section className="panel">
              <div className="panel-head">
                <h3>{formatMetricLabel(chartMetric)} — Historical Trend</h3>
                <span className="muted-count">{activeYears.map((y) => `FY${y}`).join(" → ")}</span>
              </div>
              <MultiYearLineChart rows={rows} tickers={tickers} years={activeYears} metric={chartMetric} />
            </section>

            <section className="panel">
              <div className="panel-head">
                <h3>{formatMetricLabel(chartMetric)} — Peer Comparison</h3>
                <span className="muted-count">{tickers.join(", ")}</span>
              </div>
              <ComparisonBarChart rows={rows} tickers={tickers} years={activeYears} metric={chartMetric} />
            </section>
          </div>

          <section className="panel">
            <div className="panel-head">
              <h3>Comparable Company Financials</h3>
              <span className="muted-count">Standardized SEC CompanyFacts XBRL</span>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Company</th>
                    <th>Period</th>
                    <th className="num">Revenue</th>
                    <th className="num">Operating Income</th>
                    <th className="num">Net Income</th>
                    <th className="num">Op. Margin</th>
                    <th className="num">Net Margin</th>
                    <th className="num">Current Ratio</th>
                    <th className="num">Op. Cash Flow</th>
                  </tr>
                </thead>
                <tbody>
                  {tickers.flatMap((t) =>
                    activeYears.map((yr) => {
                      const cell = (m) => rows.find((r) => r.ticker === t && r.fiscal_year === yr && r.metric === m);
                      const renderVal = (m) => {
                        const r = cell(m);
                        if (!r || r.status !== "ok") return <span className="muted-copy">—</span>;
                        return <span title={formatExactValue(r.value, r.unit)}>{formatValue(r.value, r.unit)}</span>;
                      };
                      return (
                        <tr key={`${t}-${yr}`}>
                          <td><span className="pill pill-dark">{t}</span></td>
                          <td>FY{yr}</td>
                          <td className="num mono">{renderVal("revenue")}</td>
                          <td className="num mono">{renderVal("operating_income")}</td>
                          <td className="num mono">{renderVal("net_income")}</td>
                          <td className="num mono">{renderVal("operating_margin_pct")}</td>
                          <td className="num mono">{renderVal("net_margin_pct")}</td>
                          <td className="num mono">{renderVal("current_ratio")}</td>
                          <td className="num mono">{renderVal("operating_cash_flow")}</td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </section>

          {calculations.length > 0 && (
            <section className="panel">
              <div className="panel-head">
                <h3>Ratio Calculations ({calculations.length})</h3>
                <span className="muted-count">Audited arithmetic formulas</span>
              </div>
              <div className="calc-grid">
                {calculations.slice(0, 15).map((c) => (
                  <div key={c.id} className="calc-card">
                    <div className="calc-top">
                      <strong>{c.ticker} FY{c.fiscal_year} · {formatMetricLabel(c.metric)}</strong>
                      <span className="mono calc-val">{formatValue(c.value, c.unit)}</span>
                    </div>
                    <div className="calc-formula mono">{c.formula}</div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
