import React, { useEffect, useMemo, useState } from "react";
import { BookmarkPlus, ChevronDown, ChevronUp, Download, Plus, Trash2 } from "lucide-react";
import { createWatchlist, deleteWatchlist, getAnalytics, getWatchlists } from "../api";
import { downloadRowsCsv, formatExactValue, formatMetricLabel, formatValue } from "../format";
import { ComparisonBarChart, MultiYearLineChart, SharePieChart } from "./Charts";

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

export default function AnalyticsTab({ universe, onCreateComparisonMemo }) {
  const companies = universe?.companies || [];
  const allTickers = useMemo(() => companies.map((c) => c.ticker), [companies]);

  const [selectedTickers, setSelectedTickers] = useState([]);
  const [selectedYears, setSelectedYears] = useState([]);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [showCalcs, setShowCalcs] = useState(false);
  const [openCards, setOpenCards] = useState({ overview: true, revBar: true, opmBar: true, pie: true, trend: true });

  const [watchlists, setWatchlists] = useState([]);
  const [activeWatchlistId, setActiveWatchlistId] = useState("");
  const [watchlistName, setWatchlistName] = useState("");
  const [watchlistNotice, setWatchlistNotice] = useState("");

  useEffect(() => {
    if (allTickers.length && !selectedTickers.length) {
      setSelectedTickers(allTickers.slice(0, 5));
    }
  }, [allTickers, selectedTickers.length]);

  const refreshWatchlists = () => {
    getWatchlists()
      .then((res) => setWatchlists(res.watchlists || []))
      .catch(() => {});
  };

  useEffect(() => {
    refreshWatchlists();
  }, [universe?.snapshot]);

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
    setWatchlistNotice("");
    setSelectedTickers((prev) => {
      if (prev.includes(t)) return prev.length > 1 ? prev.filter((x) => x !== t) : prev;
      if (prev.length >= 5) return prev;
      return [...prev, t];
    });
  };

  const toggleYear = (yr) => {
    setWatchlistNotice("");
    setSelectedYears((prev) => {
      if (prev.includes(yr)) return prev.length > 1 ? prev.filter((y) => y !== yr) : prev;
      return [...prev, yr].sort();
    });
  };

  const handleSaveWatchlist = async (e) => {
    e.preventDefault();
    if (!watchlistName.trim() || !selectedTickers.length || !activeYears.length) return;
    setWatchlistNotice("");
    try {
      const created = await createWatchlist({
        name: watchlistName.trim(),
        tickers: selectedTickers,
        fiscal_years: activeYears,
      });
      setWatchlistName("");
      setActiveWatchlistId(created.id);
      setWatchlistNotice(`Saved watchlist "${created.name}".`);
      refreshWatchlists();
    } catch (err) {
      setWatchlistNotice(err.message || "Could not save watchlist.");
    }
  };

  const handleLoadWatchlist = (wid) => {
    setActiveWatchlistId(wid);
    setWatchlistNotice("");
    const wl = watchlists.find((w) => w.id === wid);
    if (!wl) return;
    if (!wl.compatible) {
      const parts = [];
      if (wl.missing_tickers?.length) parts.push(`missing companies: ${wl.missing_tickers.join(", ")}`);
      if (wl.missing_years?.length) parts.push(`missing years: ${wl.missing_years.join(", ")}`);
      setWatchlistNotice(
        `Watchlist "${wl.name}" (${wl.snapshot_id}) contains selections unavailable in active snapshot (${parts.join("; ")}).`
      );
      return;
    }
    setSelectedTickers(wl.tickers);
    setSelectedYears(wl.fiscal_years);
  };

  const handleDeleteWatchlist = async () => {
    if (!activeWatchlistId) return;
    try {
      await deleteWatchlist(activeWatchlistId);
      setActiveWatchlistId("");
      setWatchlistNotice("Watchlist deleted.");
      refreshWatchlists();
    } catch (err) {
      setWatchlistNotice(err.message || "Could not delete watchlist.");
    }
  };

  const availableYears = data?.years || [];
  const activeYears = selectedYears.length ? availableYears.filter((y) => selectedYears.includes(y)) : availableYears;
  const rows = (data?.rows || []).filter((r) => activeYears.includes(r.fiscal_year));
  const tickers = data?.tickers || selectedTickers;
  const calculations = (data?.calculations || []).filter((c) => activeYears.includes(c.fiscal_year));
  const latestYr = activeYears[activeYears.length - 1];

  const getCell = (t, yr, m) => rows.find((r) => r.ticker === t && r.fiscal_year === yr && r.metric === m && r.status === "ok");
  const toggleCard = (k) => setOpenCards((prev) => ({ ...prev, [k]: !prev[k] }));

  return (
    <div className="stack-lg">
      {/* Compact Peer / Year / Watchlist Controls */}
      <section className="panel stack-md" style={{ padding: "14px 18px" }}>
        <div className="controls-bar">
          <div className="controls-group">
            <span className="field-label">Watchlist Tickers (1–5)</span>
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
            <span className="field-label">Fiscal Years</span>
            <div className="chip-wrap">
              {availableYears.map((yr) => (
                <button
                  key={yr}
                  type="button"
                  className={`scope-chip ${activeYears.includes(yr) ? "scope-chip-active" : ""}`}
                  onClick={() => toggleYear(yr)}
                >
                  FY{yr}
                </button>
              ))}
            </div>
          </div>

          <div className="inline-pills">
            <select
              id="watchlist-select"
              aria-label="Saved Watchlists"
              className="select-input"
              style={{ width: "210px" }}
              value={activeWatchlistId}
              onChange={(e) => handleLoadWatchlist(e.target.value)}
            >
              <option value="">Saved watchlists ({watchlists.length})...</option>
              {watchlists.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name} ({w.tickers.join(", ")})
                </option>
              ))}
            </select>
            {activeWatchlistId && (
              <button type="button" className="icon-btn" onClick={handleDeleteWatchlist} title="Delete watchlist">
                <Trash2 size={14} />
              </button>
            )}
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={!rows.length}
              onClick={() => downloadRowsCsv(rows, `finsight-comparables-${data?.kind || "unknown"}-${latestYr || "all"}.csv`, { snapshot: data?.snapshot, kind: data?.kind })}
            >
              <Download size={13} />
              Export CSV
            </button>
            {onCreateComparisonMemo && (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={!tickers.length || !activeYears.length}
                onClick={() => onCreateComparisonMemo({ tickers, years: activeYears })}
              >
                <BookmarkPlus size={13} />
                Create Memo
              </button>
            )}
          </div>
        </div>

        <form onSubmit={handleSaveWatchlist} style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
          <input
            type="text"
            className="ref-underline-input"
            style={{ maxWidth: "280px", fontSize: "12.5px" }}
            placeholder="Name current watchlist to save..."
            value={watchlistName}
            onChange={(e) => setWatchlistName(e.target.value)}
            maxLength={80}
          />
          <button type="submit" className="btn btn-secondary btn-sm" disabled={!watchlistName.trim()}>
            <Plus size={12} />
            Save Watchlist
          </button>
          {watchlistNotice && <span className="muted-copy">{watchlistNotice}</span>}
        </form>
      </section>

      {error && <div className="alert alert-danger">{error}</div>}
      {loading && (
        <div className="panel loading-panel">
          <div className="spinner" aria-hidden="true" />
          <span>Loading {universe?.kind === "sec" ? "SEC XBRL" : "snapshot"} financial comparisons...</span>
        </div>
      )}

      {!loading && data && (
        <>
          {/* Screenshot 4 Exact 3-Card Row: Metrics Overview | Cyan Comparison Bar | Periwinkle Ratio Bar */}
          <div className="comp-top-grid">
            <section className="panel">
              <div className="panel-head">
                <h3>Metrics Overview (FY{latestYr})</h3>
                <button type="button" className="panel-collapse-btn" onClick={() => toggleCard("overview")}>
                  {openCards.overview ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                </button>
              </div>
              {openCards.overview && (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Ticker</th>
                        <th className="num">Revenue</th>
                        <th className="num">Op. Margin</th>
                        <th className="num">Net Margin</th>
                        <th className="num">Curr. Ratio</th>
                      </tr>
                    </thead>
                    <tbody>
                      {tickers.map((t) => {
                        const rev = getCell(t, latestYr, "revenue");
                        const opm = getCell(t, latestYr, "operating_margin_pct");
                        const nm = getCell(t, latestYr, "net_margin_pct");
                        const cr = getCell(t, latestYr, "current_ratio");
                        return (
                          <tr key={t}>
                            <td><strong>{t}</strong></td>
                            <td className="num mono">{rev ? formatValue(rev.value, rev.unit) : "N/A"}</td>
                            <td className="num mono">{opm ? formatValue(opm.value, opm.unit) : "N/A"}</td>
                            <td className="num mono">{nm ? formatValue(nm.value, nm.unit) : "N/A"}</td>
                            <td className="num mono">{cr ? formatValue(cr.value, cr.unit) : "N/A"}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="panel">
              <div className="panel-head">
                <h3>Revenue Comparison (FY{latestYr})</h3>
                <button type="button" className="panel-collapse-btn" onClick={() => toggleCard("revBar")}>
                  {openCards.revBar ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                </button>
              </div>
              {openCards.revBar && (
                <ComparisonBarChart
                  rows={rows}
                  tickers={tickers}
                  years={latestYr ? [latestYr] : activeYears}
                  metric="revenue"
                  barColor="#14e3f2"
                />
              )}
            </section>

            <section className="panel">
              <div className="panel-head">
                <h3>Operating Margin Comparison</h3>
                <button type="button" className="panel-collapse-btn" onClick={() => toggleCard("opmBar")}>
                  {openCards.opmBar ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                </button>
              </div>
              {openCards.opmBar && (
                <ComparisonBarChart
                  rows={rows}
                  tickers={tickers}
                  years={latestYr ? [latestYr] : activeYears}
                  metric="operating_margin_pct"
                  barColor="#8b8cf2"
                />
              )}
            </section>
          </div>

          {/* Screenshot 4 Bottom Row: Revenue Distribution Pie + Multi-Year Trend */}
          <div className="comp-bottom-grid">
            <section className="panel">
              <div className="panel-head">
                <h3>Revenue Distribution (FY{latestYr})</h3>
                <button type="button" className="panel-collapse-btn" onClick={() => toggleCard("pie")}>
                  {openCards.pie ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                </button>
              </div>
              {openCards.pie && latestYr && (
                <SharePieChart rows={rows} tickers={tickers} year={latestYr} metric="revenue" />
              )}
            </section>

            <section className="panel">
              <div className="panel-head">
                <h3>Net Income Comparison Trend</h3>
                <button type="button" className="panel-collapse-btn" onClick={() => toggleCard("trend")}>
                  {openCards.trend ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
                </button>
              </div>
              {openCards.trend && (
                <MultiYearLineChart rows={rows} tickers={tickers} years={activeYears} metric="net_income" showArea={false} />
              )}
            </section>
          </div>

          {/* Full Multi-Year Financial Statements Table */}
          <section className="panel">
            <div className="panel-head">
              <div>
                <h3>Full Comparable Financials ({data.snapshot})</h3>
                <span className="muted-copy">
                  Issuer-specific fiscal period ends shown. Missing figures remain N/A.
                </span>
              </div>
              <button type="button" className="text-btn" onClick={() => setShowCalcs((v) => !v)}>
                {showCalcs ? "Hide Formulas" : `Ratio Formulas (${calculations.length})`}
              </button>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Company</th>
                    <th>Period</th>
                    <th>Period End</th>
                    <th className="num">Revenue</th>
                    <th className="num">Op. Income</th>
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
                      const periodEnd = cell("revenue")?.period_end || cell("net_income")?.period_end || "—";
                      const renderVal = (m) => {
                        const r = cell(m);
                        if (!r || r.status !== "ok") return <span className="muted-copy">N/A</span>;
                        return <span title={formatExactValue(r.value, r.unit)}>{formatValue(r.value, r.unit)}</span>;
                      };
                      return (
                        <tr key={`${t}-${yr}`}>
                          <td><strong>{t}</strong></td>
                          <td>FY{yr}</td>
                          <td className="mono">{periodEnd}</td>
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

            {showCalcs && calculations.length > 0 && (
              <div className="calc-grid" style={{ marginTop: "14px" }}>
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
            )}
          </section>
        </>
      )}
    </div>
  );
}
