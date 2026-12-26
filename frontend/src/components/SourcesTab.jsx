import React, { useMemo, useState } from "react";
import { runQuery } from "../api";
import { EvidenceDrawer } from "./EvidenceDrawer";

export default function SourcesTab({ universe }) {
  const companies = universe?.companies || [];
  const [searchTicker, setSearchTicker] = useState("ALL");
  const [searchYear, setSearchYear] = useState("ALL");
  const [passageQuery, setPassageQuery] = useState("");
  const [searchResult, setSearchResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const allYears = useMemo(
    () => Array.from(new Set(companies.flatMap((c) => c.years.map((y) => y.year)))).sort(),
    [companies]
  );

  const filings = useMemo(() => {
    const out = [];
    for (const c of companies) {
      for (const y of c.years || []) {
        out.push({
          ticker: c.ticker,
          company: c.name,
          year: y.year,
          period_end: y.period_end,
          doc_id: y.doc_id,
          source_url: y.source_url,
        });
      }
    }
    return out.sort((a, b) => a.ticker.localeCompare(b.ticker) || a.year - b.year);
  }, [companies]);

  const onSearchPassages = async (e) => {
    e.preventDefault();
    if (!passageQuery.trim()) return;
    setLoading(true);
    setError("");
    const chosenTickers = searchTicker === "ALL" ? companies.slice(0, 2).map((c) => c.ticker) : [searchTicker];
    const chosenYears = searchYear === "ALL" ? [allYears[allYears.length - 1]].filter(Boolean) : [Number(searchYear)];
    try {
      const res = await runQuery({
        question: passageQuery.trim(),
        tickers: chosenTickers,
        fiscal_years: chosenYears,
        mode: "reranked",
      });
      setSearchResult(res);
    } catch (err) {
      setError(err.message || "Filing search failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="stack-lg">
      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>Filing Keyword &amp; Topic Search</h3>
            <span className="muted-copy">Search across SEC Form 10-K disclosures with section coordinates and direct filing preview.</span>
          </div>
          <span className="muted-count">{universe?.chunks_count?.toLocaleString() || "—"} sections &amp; passages</span>
        </div>
        <form onSubmit={onSearchPassages} className="search-inline-form">
          <select className="select-input" value={searchTicker} onChange={(e) => setSearchTicker(e.target.value)}>
            <option value="ALL">Top 2 Companies</option>
            {companies.map((c) => (
              <option key={c.ticker} value={c.ticker}>{c.ticker} — {c.name}</option>
            ))}
          </select>
          <select className="select-input" value={searchYear} onChange={(e) => setSearchYear(e.target.value)}>
            <option value="ALL">Latest FY</option>
            {allYears.map((yr) => (
              <option key={yr} value={yr}>FY{yr}</option>
            ))}
          </select>
          <input
            type="text"
            className="text-input"
            placeholder="Search disclosures (e.g., cybersecurity, supply chain concentration, antitrust)..."
            value={passageQuery}
            onChange={(e) => setPassageQuery(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? "Searching..." : "Search Filings"}
          </button>
        </form>
        {error && <div className="alert alert-danger">{error}</div>}
      </section>

      {searchResult && (
        <EvidenceDrawer
          citations={searchResult.citations || []}
          title={`Matching Form 10-K Passages (${searchResult.scope?.tickers?.join(", ")} · ${searchResult.scope?.fiscal_years?.map((y) => `FY${y}`).join(", ")})`}
        />
      )}

      <section className="panel">
        <div className="panel-head">
          <h3>SEC Form 10-K Filings</h3>
          <span className="muted-count">{filings.length} audited filing{filings.length === 1 ? "" : "s"}</span>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Ticker</th>
                <th>Company Name</th>
                <th>Fiscal Year</th>
                <th>Period End</th>
                <th>Accession Number</th>
                <th>Original Filing</th>
              </tr>
            </thead>
            <tbody>
              {filings.map((f) => (
                <tr key={f.doc_id}>
                  <td><span className="pill pill-dark">{f.ticker}</span></td>
                  <td>{f.company}</td>
                  <td>FY{f.year}</td>
                  <td className="mono">{f.period_end}</td>
                  <td className="mono">{f.doc_id}</td>
                  <td>
                    {typeof f.source_url === "string" && f.source_url.startsWith("https://") ? (
                      <a className="ext-link" href={f.source_url} target="_blank" rel="noreferrer">
                        SEC EDGAR ↗
                      </a>
                    ) : (
                      <span className="muted-copy">Local Fixture</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
