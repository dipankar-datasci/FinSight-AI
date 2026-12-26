import React, { useEffect, useMemo, useState } from "react";
import { getAnalytics } from "../api";
import { formatMetricLabel, formatValue } from "../format";

const METRIC_GROUPS = [
  {
    group: "Income Statement",
    metrics: ["revenue", "operating_income", "net_income"],
  },
  {
    group: "Balance Sheet",
    metrics: ["assets", "current_assets", "current_liabilities", "total_liabilities", "cash_and_equivalents"],
  },
  {
    group: "Cash Flow",
    metrics: ["operating_cash_flow"],
  },
  {
    group: "Financial Ratios",
    metrics: [
      "revenue_growth_pct",
      "operating_margin_pct",
      "net_margin_pct",
      "current_ratio",
      "operating_cash_flow_margin_pct",
    ],
  },
];

const RESEARCH_TEMPLATES = [
  {
    category: "Peer Comparables",
    items: [
      {
        label: "FY2024 Operating & Net Margin Comparison",
        question: "Compare operating margin and net margin across AAPL, MSFT, GOOGL, AMZN, and META in FY2024.",
        tickers: ["AAPL", "MSFT", "GOOGL", "AMZN", "META"],
        years: [2024],
      },
      {
        label: "3-Year Cash Flow & Revenue Trajectory",
        question: "Compare Microsoft and Apple revenue, operating cash flow, and operating cash flow margin from 2022 to 2024.",
        tickers: ["AAPL", "MSFT"],
        years: [2022, 2023, 2024],
      },
    ],
  },
  {
    category: "Risk & Regulatory Intelligence",
    items: [
      {
        label: "Apple Supply Chain Risk Disclosures",
        question: "What supply chain and component sourcing risks did Apple disclose in its FY2024 Form 10-K?",
        tickers: ["AAPL"],
        years: [2024],
      },
      {
        label: "Meta Regulatory Risk Evolution (FY22 vs FY24)",
        question: "How did Meta's regulatory and privacy risk disclosures evolve between FY2022 and FY2024?",
        tickers: ["META"],
        years: [2022, 2024],
      },
    ],
  },
  {
    category: "Integrated Fundamental Analysis",
    items: [
      {
        label: "Amazon Earnings & AWS Competitive Risks",
        question: "What was Amazon's net profit after tax in 2024, and what AWS or cloud competition risks were cited?",
        tickers: ["AMZN"],
        years: [2024],
      },
      {
        label: "Short-Term Liquidity Ratio Analysis",
        question: "What is Apple's ratio of current assets and current liabilities in FY2024?",
        tickers: ["AAPL"],
        years: [2024],
      },
    ],
  },
  {
    category: "Compliance & Scope Controls",
    items: [
      {
        label: "Annual Period Boundary Check",
        question: "What was Apple's Q2 2024 revenue?",
        tickers: ["AAPL"],
        years: [2024],
      },
      {
        label: "Financial Metric Disambiguation",
        question: "What was Alphabet's total profit in 2024?",
        tickers: ["GOOGL"],
        years: [2024],
      },
    ],
  },
];

export default function DashboardTab({ universe, onLaunchPrompt, onNavigate }) {
  const companies = universe?.companies || [];
  const filingsCount = companies.reduce((acc, c) => acc + (c.years?.length || 0), 0);
  const allYears = useMemo(
    () => Array.from(new Set(companies.flatMap((c) => c.years.map((y) => y.year)))).sort(),
    [companies]
  );
  const latestYear = allYears[allYears.length - 1];

  const [snapshotRows, setSnapshotRows] = useState([]);

  useEffect(() => {
    if (!companies.length) return;
    let cancelled = false;
    getAnalytics(
      companies.map((c) => c.ticker),
      ["revenue", "operating_margin_pct", "net_income"]
    )
      .then((res) => {
        if (!cancelled) setSnapshotRows(res.rows || []);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [companies]);

  const resolveScope = (item) => {
    const availTickers = new Set(companies.map((c) => c.ticker));
    const chosenTickers = item.tickers.filter((t) => availTickers.has(t));
    const tickers = chosenTickers.length ? chosenTickers : companies.slice(0, 2).map((c) => c.ticker);
    const chosenYears = item.years.filter((y) => allYears.includes(y));
    const years = chosenYears.length ? chosenYears : allYears.slice(-1);
    return { question: item.question, tickers, years };
  };

  const getIssuerStat = (ticker, metric) =>
    snapshotRows.find((r) => r.ticker === ticker && r.fiscal_year === latestYear && r.metric === metric && r.status === "ok");

  return (
    <div className="stack-lg">
      <section className="hero-banner">
        <div>
          <span className="eyebrow">Corporate Financial Intelligence</span>
          <h2>SEC Form 10-K &amp; XBRL Research Platform</h2>
          <p className="hero-copy">
            Analyze audited XBRL financial statements and SEC Form 10-K disclosures with deterministic arithmetic,
            exact filing coordinates, and source-verified citations across multi-year company cohorts.
          </p>
        </div>
        <div className="hero-actions">
          <button type="button" className="btn btn-primary" onClick={() => onNavigate("assistant")}>
            Open AI Research Search
          </button>
          <button type="button" className="btn btn-ghost-light" onClick={() => onNavigate("analytics")}>
            Open Financials &amp; Comps
          </button>
        </div>
      </section>

      <section className="kpi-grid">
        <div className="kpi-card">
          <span className="kpi-label">Company Coverage</span>
          <strong className="kpi-value">{companies.length} Public Companies</strong>
          <span className="kpi-sub">{filingsCount} Form 10-K filings ({allYears.length ? `FY${allYears[0]}–FY${latestYear}` : "—"})</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Filing Knowledge Base</span>
          <strong className="kpi-value">{universe?.chunks_count?.toLocaleString() || "—"} Sections &amp; Passages</strong>
          <span className="kpi-sub">{universe?.facts_count ?? "—"} audited XBRL statement line items</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Standardized Metrics</span>
          <strong className="kpi-value">{universe?.metrics?.length || 14} Financial Metrics</strong>
          <span className="kpi-sub">9 GAAP statement items · 5 standardized ratios</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Audit &amp; Provenance</span>
          <strong className="kpi-value">100% Source-Linked</strong>
          <span className="kpi-sub">Direct XBRL lineage &amp; exact filing coordinates</span>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h3>Company Profiles ({latestYear ? `FY${latestYear}` : "Latest"})</h3>
            <span className="muted-copy">Select any company to generate an executive financial and risk briefing.</span>
          </div>
          <span className="muted-count">{companies.length} companies covered</span>
        </div>
        <div className="issuer-grid">
          {companies.map((c) => {
            const sortedYears = [...(c.years || [])].sort((a, b) => a.year - b.year);
            const rev = getIssuerStat(c.ticker, "revenue");
            const opm = getIssuerStat(c.ticker, "operating_margin_pct");
            const net = getIssuerStat(c.ticker, "net_income");
            return (
              <div key={c.ticker} className="issuer-card">
                <div className="issuer-head">
                  <div>
                    <span className="pill pill-dark">{c.ticker}</span>
                    <h4>{c.name}</h4>
                  </div>
                  <span className="issuer-years">{sortedYears.map((y) => `FY${y.year}`).join(" · ")}</span>
                </div>
                <div className="issuer-stats">
                  <div>
                    <span>Revenue</span>
                    <strong className="mono">{rev ? formatValue(rev.value, rev.unit) : "—"}</strong>
                  </div>
                  <div>
                    <span>Op. Margin</span>
                    <strong className="mono">{opm ? formatValue(opm.value, opm.unit) : "—"}</strong>
                  </div>
                  <div>
                    <span>Net Income</span>
                    <strong className="mono">{net ? formatValue(net.value, net.unit) : "—"}</strong>
                  </div>
                </div>
                <button
                  type="button"
                  className="issuer-cta"
                  onClick={() =>
                    onLaunchPrompt({
                      question: `Report ${c.name} (${c.ticker}) revenue, operating margin, and net income for FY${latestYear}, and summarize key risk factors disclosed in Item 1A.`,
                      tickers: [c.ticker],
                      years: [latestYear].filter(Boolean),
                    })
                  }
                >
                  View Company Brief →
                </button>
              </div>
            );
          })}
        </div>
      </section>

      <div className="two-col">
        <section className="panel">
          <div className="panel-head">
            <h3>Research Templates</h3>
            <span className="muted-count">Runs in AI Research Search</span>
          </div>
          <div className="scenario-grid">
            {RESEARCH_TEMPLATES.map((group) => (
              <div key={group.category} className="scenario-group">
                <h4>{group.category}</h4>
                <div className="scenario-list">
                  {group.items.map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      className="scenario-btn"
                      onClick={() => onLaunchPrompt(resolveScope(item))}
                    >
                      <span className="scenario-label">{item.label}</span>
                      <span className="scenario-q">{item.question}</span>
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <h3>Supported Financial Metrics</h3>
            <span className="muted-count">Standardized GAAP &amp; ratio definitions</span>
          </div>
          <div className="taxonomy-groups">
            {METRIC_GROUPS.map((g) => (
              <div key={g.group} className="taxonomy-group">
                <h4>{g.group}</h4>
                <div className="taxonomy-pills">
                  {g.metrics.map((m) => (
                    <span key={m} className="taxonomy-chip">
                      {formatMetricLabel(m)}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
