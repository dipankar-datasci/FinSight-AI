import { hasSecSource } from "../provenance";
import React, { useMemo, useState } from "react";
import { ExternalLink, Search } from "lucide-react";
import { runQuery } from "../api";
import { EvidenceDrawer } from "./EvidenceDrawer";

export default function SourcesTab({ universe, onAskAboutFiling }) {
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
        if (searchTicker !== "ALL" && c.ticker !== searchTicker) continue;
        if (searchYear !== "ALL" && y.year !== Number(searchYear)) continue;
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
    return out.sort((a, b) => a.ticker.localeCompare(b.ticker) || b.year - a.year);
  }, [companies, searchTicker, searchYear]);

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
      {/* Reference Filings Search Header matching Video 02:35 */}
      <section className="panel">
        <form onSubmit={onSearchPassages} className="search-inline-form" style={{ alignItems: "end" }}>
          <div className="field-block">
            <label htmlFor="filings-ticker" className="ref-search-label">Company Symbol</label>
            <select id="filings-ticker" className="select-input" value={searchTicker} onChange={(e) => setSearchTicker(e.target.value)}>
              <option value="ALL">All Companies</option>
              {companies.map((c) => (
                <option key={c.ticker} value={c.ticker}>{c.ticker} — {c.name}</option>
              ))}
            </select>
          </div>
          <div className="field-block">
            <label htmlFor="filings-year" className="ref-search-label">Fiscal Year</label>
            <select id="filings-year" className="select-input" value={searchYear} onChange={(e) => setSearchYear(e.target.value)}>
              <option value="ALL">All FYs</option>
              {allYears.map((yr) => (
                <option key={yr} value={yr}>FY{yr}</option>
              ))}
            </select>
          </div>
          <div className="field-block">
            <label htmlFor="filings-kw" className="ref-search-label">Search Disclosure Clauses</label>
            <input
              id="filings-kw"
              type="text"
              className="ref-underline-input"
              placeholder="e.g., cybersecurity, supply chain, antitrust..."
              value={passageQuery}
              onChange={(e) => setPassageQuery(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={loading || !passageQuery.trim()}>
            <Search size={14} />
            {loading ? "Searching..." : "Search Reports"}
          </button>
        </form>
        {error && <div className="alert alert-danger" style={{ marginTop: "10px" }}>{error}</div>}
      </section>

      {searchResult && (
        <EvidenceDrawer
          datasetKind={searchResult.dataset_kind}
          citations={searchResult.citations || []}
          title={`Matching Passages (${searchResult.scope?.tickers?.join(", ")} · ${searchResult.scope?.fiscal_years?.map((y) => `FY${y}`).join(", ")})`}
        />
      )}

      {/* Reference Filings Table matching Video 02:40 */}
      <section className="panel">
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>PERIOD END</th>
                <th>TYPE</th>
                <th>{universe?.kind === "sec" ? "ACCESSION" : "DOCUMENT ID"}</th>
                <th>LINK</th>
                <th>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {filings.map((f) => (
                <tr key={f.doc_id}>
                  <td className="mono">{f.period_end} (FY{f.year})</td>
                  <td><strong>{f.ticker} {universe?.kind === "sec" ? "10-K" : universe?.kind === "synthetic" ? "Fictional report" : "Report"}</strong> <span className="muted-copy">— {f.company}</span></td>
                  <td className="mono muted-copy">{f.doc_id}</td>
                  <td>
                    {hasSecSource(universe?.kind, f.source_url) ? (
                      <a
                        className="btn btn-secondary btn-sm"
                        style={{ borderColor: "var(--accent)", color: "var(--accent)" }}
                        href={f.source_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        View Report
                        <ExternalLink size={12} />
                      </a>
                    ) : (
                      <span className="muted-copy">{universe?.kind === "synthetic" ? "Local fictional fixture" : "No external source link"}</span>
                    )}
                  </td>
                  <td>
                    {onAskAboutFiling && (
                      <button
                        type="button"
                        className="btn btn-sm"
                        style={{ background: "#f8fafc", color: "#0a1220" }}
                        onClick={() => onAskAboutFiling(f)}
                      >
                        Chat
                      </button>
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
