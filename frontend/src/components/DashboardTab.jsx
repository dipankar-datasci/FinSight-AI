import { getQuickBriefs } from "../provenance";
import React, { useEffect, useMemo, useState } from "react";
import { BarChart2, ChevronDown, ChevronUp, X } from "lucide-react";
import { getAnalytics } from "../api";
import { formatMetricLabel, formatValue } from "../format";
import { MultiYearLineChart } from "./Charts";

const RANGE_METRICS = [
  { id: "revenue", tag: "REV" },
  { id: "operating_income", tag: "OP INC" },
  { id: "net_income", tag: "NET" },
  { id: "operating_margin_pct", tag: "OPM%" },
  { id: "operating_cash_flow", tag: "CF" },
  { id: "current_ratio", tag: "CR" },
];

const QUICK_BRIEFS = [
  {
    label: "Compare operating margin and net margin across AAPL, MSFT, GOOGL, AMZN, and META in FY2024.",
    tickers: ["AAPL", "MSFT", "GOOGL", "AMZN", "META"],
    years: [2024],
  },
  {
    label: "What supply chain and component sourcing risks did Apple disclose in its FY2024 Form 10-K?",
    tickers: ["AAPL"],
    years: [2024],
  },
  {
    label: "How did Meta's regulatory and privacy risk disclosures evolve between FY2022 and FY2024?",
    tickers: ["META"],
    years: [2022, 2024],
  },
];

export default function DashboardTab({ universe, onLaunchPrompt, onNavigate }) {
  const companies = universe?.companies || [];
  const allTickers = useMemo(() => companies.map((c) => c.ticker), [companies]);
  const allYears = useMemo(
    () => Array.from(new Set(companies.flatMap((c) => c.years.map((y) => y.year)))).sort(),
    [companies]
  );
  const latestYear = allYears[allYears.length - 1];
  const quickBriefs = getQuickBriefs(universe, QUICK_BRIEFS);

  const [searchText, setSearchText] = useState("");
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [focusTicker, setFocusTicker] = useState("");
  const [chartMetric, setChartMetric] = useState("revenue");
  const [watchlistTickers, setWatchlistTickers] = useState([]);
  const [addTickerText, setAddTickerText] = useState("");

  const [chartOpen, setChartOpen] = useState(true);
  const [watchOpen, setWatchOpen] = useState(true);
  const [metricsOpen, setMetricsOpen] = useState(true);
  const [filingsOpen, setFilingsOpen] = useState(true);

  const [snapshotRows, setSnapshotRows] = useState([]);
  const [analyticsError, setAnalyticsError] = useState("");
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    if (allTickers.length && !focusTicker) {
      setFocusTicker(allTickers[0]);
      setSearchText(allTickers[0]);
    }
    if (allTickers.length && !watchlistTickers.length) {
      setWatchlistTickers(allTickers.slice(0, 4));
    }
  }, [allTickers, focusTicker, watchlistTickers.length]);

  useEffect(() => {
    if (!companies.length) return;
    let cancelled = false;
    setAnalyticsError("");
    getAnalytics(
      companies.map((c) => c.ticker),
      ["revenue", "operating_income", "net_income", "operating_margin_pct", "current_ratio", "operating_cash_flow"]
    )
      .then((res) => {
        if (!cancelled) setSnapshotRows(res.rows || []);
      })
      .catch((err) => {
        if (!cancelled) setAnalyticsError(err.message || "Unable to load company summary metrics.");
      });
    return () => {
      cancelled = true;
    };
  }, [companies, reloadTick]);

  const activeCompany = companies.find((c) => c.ticker === focusTicker) || companies[0];
  const activeRows = snapshotRows.filter((r) => r.ticker === activeCompany?.ticker);

  const filteredMatches = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    if (!q) return companies;
    return companies.filter(
      (c) => c.ticker.toLowerCase().includes(q) || c.name.toLowerCase().includes(q)
    );
  }, [companies, searchText]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setDropdownOpen(false);
    const q = searchText.trim();
    if (!q) return;
    const exact = companies.find(
      (c) => c.ticker.toLowerCase() === q.toLowerCase() || c.name.toLowerCase() === q.toLowerCase()
    );
    if (exact) {
      setFocusTicker(exact.ticker);
      return;
    }
    if (filteredMatches.length === 1 && q.length <= 5) {
      setFocusTicker(filteredMatches[0].ticker);
      setSearchText(filteredMatches[0].ticker);
      return;
    }
    onLaunchPrompt({
      question: q,
      tickers: activeCompany ? [activeCompany.ticker] : [],
      years: latestYear ? [latestYear] : [],
    });
  };

  const handleAddToWatchlist = (e) => {
    e.preventDefault();
    const t = addTickerText.trim().toUpperCase();
    if (!t) return;
    const match = companies.find((c) => c.ticker === t);
    if (match && !watchlistTickers.includes(match.ticker)) {
      setWatchlistTickers((prev) => [...prev, match.ticker]);
      setAddTickerText("");
    }
  };

  const removeFromWatchlist = (t) => {
    setWatchlistTickers((prev) => prev.filter((x) => x !== t));
  };

  const getStat = (ticker, metric) =>
    snapshotRows.find((r) => r.ticker === ticker && r.fiscal_year === latestYear && r.metric === metric && r.status === "ok");

  return (
    <div className="stack-lg">
      {/* Reference Top Full-Width Search Card */}
      <form onSubmit={handleSearchSubmit} className="ref-search-card">
        <div className="ref-search-field">
          <label htmlFor="dash-ticker-search" className="ref-search-label">
            Search Ticker or Research Question
          </label>
          <input
            id="dash-ticker-search"
            type="text"
            className="ref-underline-input"
            value={searchText}
            onFocus={() => setDropdownOpen(true)}
            onBlur={() => setTimeout(() => setDropdownOpen(false), 160)}
            onChange={(e) => {
              setSearchText(e.target.value);
              setDropdownOpen(true);
            }}
            placeholder={allTickers.length ? `${allTickers.join(", ")} or ask AI...` : "Search companies or ask AI..."}
          />
        </div>
        <button type="submit" className="btn btn-primary">
          Search
        </button>

        {dropdownOpen && filteredMatches.length > 0 && (
          <div className="ref-autocomplete-menu">
            {filteredMatches.map((c) => (
              <button
                key={c.ticker}
                type="button"
                className="ref-autocomplete-row"
                onMouseDown={(ev) => {
                  ev.preventDefault();
                  setFocusTicker(c.ticker);
                  setSearchText(c.ticker);
                  setDropdownOpen(false);
                }}
              >
                <span>
                  <span className="ref-autocomplete-ticker">{c.ticker}</span>
                  <span>{c.name}</span>
                </span>
                <span className="muted-copy">{universe?.kind === "sec" ? "SEC 10-K" : universe?.kind === "synthetic" ? "Fictional report" : "Report"}</span>
              </button>
            ))}
          </div>
        )}
      </form>

      {analyticsError && (
        <div className="alert alert-warning" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span><strong>Company metrics unavailable:</strong> {analyticsError}</span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setReloadTick((t) => t + 1)}>
            Retry
          </button>
        </div>
      )}

      {/* Reference 2-Column Split: Financial Trend History + Watchlist */}
      <div className="dash-split-grid">
        <section className="panel">
          <div className="panel-head">
            <h3>
              {activeCompany ? `${activeCompany.ticker} ${formatMetricLabel(chartMetric)} History` : "Financial History"}
            </h3>
            <button type="button" className="panel-collapse-btn" onClick={() => setChartOpen((o) => !o)} aria-label="Toggle chart">
              {chartOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>
          </div>

          {chartOpen && (
            <>
              <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: "10px" }}>
                <div className="range-pill-bar">
                  {RANGE_METRICS.map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      className={`range-pill ${chartMetric === m.id ? "range-pill-active" : ""}`}
                      onClick={() => setChartMetric(m.id)}
                    >
                      {m.tag}
                    </button>
                  ))}
                </div>
              </div>

              <MultiYearLineChart
                rows={activeRows}
                tickers={activeCompany ? [activeCompany.ticker] : []}
                years={allYears}
                metric={chartMetric}
                showArea
                lineColor="#14d97e"
              />
            </>
          )}
        </section>

        <section className="panel">
          <div className="panel-head">
            <h3>Watchlist</h3>
            <button type="button" className="panel-collapse-btn" onClick={() => setWatchOpen((o) => !o)} aria-label="Toggle watchlist">
              {watchOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>
          </div>

          {watchOpen && (
            <>
              <form onSubmit={handleAddToWatchlist} style={{ display: "flex", gap: "10px", alignItems: "flex-end" }}>
                <div style={{ flex: 1 }}>
                  <input
                    type="text"
                    className="ref-underline-input"
                    placeholder="Add Ticker (e.g. META)"
                    value={addTickerText}
                    onChange={(e) => setAddTickerText(e.target.value)}
                    list="covered-tickers-list"
                  />
                  <datalist id="covered-tickers-list">
                    {allTickers.map((t) => (
                      <option key={t} value={t} />
                    ))}
                  </datalist>
                </div>
                <button type="submit" className="btn btn-primary btn-sm">Add</button>
              </form>

              <div className="ref-watchlist-list">
                {watchlistTickers.map((t) => (
                  <div
                    key={t}
                    className={`ref-watchlist-row ${focusTicker === t ? "ref-watchlist-row-active" : ""}`}
                  >
                    <span style={{ cursor: "pointer" }} onClick={() => { setFocusTicker(t); setSearchText(t); }}>
                      {t}
                    </span>
                    <div className="ref-watchlist-actions">
                      <button
                        type="button"
                        className="ref-mini-chart-btn"
                        title={`View ${t} chart`}
                        onClick={() => { setFocusTicker(t); setSearchText(t); }}
                      >
                        <BarChart2 size={13} />
                      </button>
                      <button
                        type="button"
                        className="ref-remove-btn"
                        title={`Remove ${t}`}
                        onClick={() => removeFromWatchlist(t)}
                      >
                        <X size={14} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <button
                type="button"
                className="btn btn-primary"
                style={{ width: "100%" }}
                onClick={() => onNavigate("analytics")}
              >
                Compare Watchlist
              </button>
            </>
          )}
        </section>
      </div>

      {/* Financial metrics from the active snapshot */}
      <section className="panel">
        <div className="panel-head">
          <h3>Key Metrics (FY{latestYear || "Latest"})</h3>
          <button type="button" className="panel-collapse-btn" onClick={() => setMetricsOpen((o) => !o)} aria-label="Toggle key metrics">
            {metricsOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
        </div>

        {metricsOpen && activeCompany && (
          <div className="key-metrics-5">
            {[
              { label: "Revenue", metric: "revenue" },
              { label: "Operating Income", metric: "operating_income" },
              { label: "Net Income", metric: "net_income" },
              { label: "Operating Margin", metric: "operating_margin_pct" },
              { label: "Current Ratio", metric: "current_ratio" },
            ].map((item) => {
              const s = getStat(activeCompany.ticker, item.metric);
              return (
                <div key={item.metric} className="key-metric-tile">
                  <span>{item.label}</span>
                  <strong>{s ? formatValue(s.value, s.unit) : "N/A"}</strong>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Reference Band 4: Research Prompts & Corpus Filings Feed */}
      <section className="panel">
        <div className="panel-head">
          <h3>Quick Research Briefs ({universe?.snapshot || "No snapshot"})</h3>
          <button type="button" className="panel-collapse-btn" onClick={() => setFilingsOpen((o) => !o)} aria-label="Toggle briefs">
            {filingsOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
        </div>

        {filingsOpen && (
          <div className="stack-md">
            {quickBriefs.map((b, idx) => (
              <div
                key={idx}
                className="ref-watchlist-row"
                style={{ cursor: "pointer", padding: "12px 14px" }}
                onClick={() => onLaunchPrompt({ question: b.label, tickers: b.tickers, years: b.years })}
              >
                <div style={{ display: "flex", flexDirection: "column", gap: "3px" }}>
                  <span style={{ color: "var(--accent)", fontSize: "11px" }}>
                    {b.tickers.join(", ")} · {b.years.map((y) => `FY${y}`).join(", ")}
                  </span>
                  <span style={{ fontWeight: 500 }}>{b.label}</span>
                </div>
                <span className="text-btn">Ask AI →</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
