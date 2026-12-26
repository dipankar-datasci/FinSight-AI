import React, { useEffect, useState } from "react";
import { getHealth, getUniverse } from "./api";
import AnalyticsTab from "./components/AnalyticsTab";
import AssistantTab from "./components/AssistantTab";
import DashboardTab from "./components/DashboardTab";
import EvaluationTab from "./components/EvaluationTab";
import SourcesTab from "./components/SourcesTab";

const TABS = [
  { id: "dashboard", label: "Dashboard" },
  { id: "assistant", label: "AI Research Search" },
  { id: "analytics", label: "Financials & Comps" },
  { id: "sources", label: "SEC Filings" },
  { id: "evaluation", label: "Model Governance" },
];

export default function App() {
  const [tab, setTab] = useState("dashboard");
  const [health, setHealth] = useState(null);
  const [universe, setUniverse] = useState(null);
  const [bootError, setBootError] = useState("");

  const [question, setQuestion] = useState("");
  const [tickers, setTickers] = useState([]);
  const [years, setYears] = useState([]);
  const [mode, setMode] = useState("agentic");
  const [history, setHistory] = useState([]);
  const [activeIdx, setActiveIdx] = useState(0);
  const [pendingPrompt, setPendingPrompt] = useState(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getHealth(), getUniverse().catch(() => null)])
      .then(([h, u]) => {
        if (cancelled) return;
        setHealth(h);
        if (u) {
          setUniverse(u);
          const availTickers = (u.companies || []).map((c) => c.ticker);
          const availYears = Array.from(
            new Set((u.companies || []).flatMap((c) => c.years.map((y) => y.year)))
          ).sort();
          setTickers(availTickers.slice(0, 2));
          setYears(availYears.slice(-2));
        }
      })
      .catch((err) => {
        if (!cancelled) setBootError(err.message || "Unable to connect to FinSight API.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleLaunchPrompt = (promptObj) => {
    setQuestion(promptObj.question);
    if (promptObj.tickers?.length) setTickers(promptObj.tickers);
    if (promptObj.years?.length) setYears(promptObj.years);
    setPendingPrompt({ ...promptObj, nonce: Date.now() });
    setTab("assistant");
  };

  const filingsCount = (universe?.companies || []).reduce((acc, c) => acc + (c.years?.length || 0), 0);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand-block">
            <div className="brand-mark" aria-hidden="true">
              <span>FS</span>
            </div>
            <div>
              <div className="brand-title-row">
                <h1>FinSight AI</h1>
                <span className="tier-badge">Institutional Edition</span>
              </div>
              <p className="brand-sub">
                SEC Form 10-K &amp; XBRL Corporate Intelligence Platform
              </p>
            </div>
          </div>

          <div className="status-pills">
            <span className={`status-dot ${health?.status === "ok" ? "dot-ok" : "dot-warn"}`}>
              {health?.status === "ok" ? "Data Ready" : health ? "Setup Required" : "Connecting"}
            </span>
            {universe && (
              <span className="header-meta">
                {universe.companies?.length || 0} Companies · {filingsCount} Form 10-K Filings · SEC EDGAR
              </span>
            )}
          </div>
        </div>

        <nav className="tabbar" aria-label="Workspace Navigation">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`tab-btn ${tab === t.id ? "tab-btn-active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="main-container">
        {bootError && (
          <div className="alert alert-danger">
            <strong>Connection Error:</strong> {bootError}
          </div>
        )}

        {tab === "dashboard" && (
          <DashboardTab
            health={health}
            universe={universe}
            onLaunchPrompt={handleLaunchPrompt}
            onNavigate={setTab}
          />
        )}

        {tab === "assistant" && (
          <AssistantTab
            universe={universe}
            question={question}
            setQuestion={setQuestion}
            tickers={tickers}
            setTickers={setTickers}
            years={years}
            setYears={setYears}
            mode={mode}
            setMode={setMode}
            history={history}
            setHistory={setHistory}
            activeIdx={activeIdx}
            setActiveIdx={setActiveIdx}
            pendingPrompt={pendingPrompt}
            onClearPendingPrompt={() => setPendingPrompt(null)}
          />
        )}

        {tab === "analytics" && <AnalyticsTab universe={universe} />}
        {tab === "sources" && <SourcesTab universe={universe} />}
        {tab === "evaluation" && <EvaluationTab />}
      </main>

      <footer className="app-footer">
        <span>FinSight AI · Audited SEC Form 10-K &amp; XBRL Research Platform</span>
        <span>For institutional financial research &amp; due diligence · Not investment advice</span>
      </footer>
    </div>
  );
}
