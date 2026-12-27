import { datasetLabel, datasetNotice } from "./provenance";
import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  BookOpen,
  Bot,
  ChevronRight,
  ClipboardList,
  FileText,
  LayoutGrid,
  LogOut,
  Moon,
  ShieldCheck,
  Sun,
} from "lucide-react";
import {
  getAuthConfig,
  getHealth,
  getMe,
  getUniverse,
  logoutAccount,
  setCsrfToken,
  setUnauthorizedHandler,
  updateProfile,
} from "./api";
import AnalyticsTab from "./components/AnalyticsTab";
import AssistantTab from "./components/AssistantTab";
import DashboardTab from "./components/DashboardTab";
import EvaluationTab from "./components/EvaluationTab";
import LoginPage from "./components/LoginPage";
import ResearchMemosTab from "./components/ResearchMemosTab";
import RiskScreenerTab from "./components/RiskScreenerTab";
import SourcesTab from "./components/SourcesTab";

const THEME_STORAGE_KEY = "finsight.theme";

function getInitialTheme() {
  try {
    const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    // Ignore storage access failures
  }
  return "dark";
}

const TABS = [
  { id: "dashboard", label: "Analyst Dashboard", tooltip: "Dashboard", Icon: LayoutGrid },
  { id: "analytics", label: "Watchlist Comparison", tooltip: "Watchlist Comparison", Icon: ClipboardList },
  { id: "assistant", label: "AI Assistant", tooltip: "AI Assistant", Icon: Bot },
  { id: "sources", label: "Filings & Reports", tooltip: "Filings & Reports", Icon: FileText },
  { id: "screener", label: "Risk & Disclosure Screener", tooltip: "Risk Screener", Icon: ShieldCheck },
  { id: "memos", label: "Research Memos", tooltip: "Research Memos", Icon: BookOpen },
  { id: "evaluation", label: "System Governance", tooltip: "Governance & Audit", Icon: Activity },
];

export function BrandShieldIcon({ size = 20 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <path
        d="M16 3L27 7.5V15.5C27 22.1 22.2 27.6 16 29.5C9.8 27.6 5 22.1 5 15.5V7.5L16 3Z"
        stroke="#0a3b5c"
        strokeWidth="2.4"
        fill="none"
      />
      <path
        d="M9.5 19.5L13.5 15L17 17.5L23.5 10.5"
        stroke="#0c8599"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M19.5 10.5H23.5V14.5" stroke="#0c8599" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function App() {
  const [theme, setTheme] = useState(getInitialTheme);
  const [authReady, setAuthReady] = useState(false);
  const [user, setUser] = useState(null);
  const [registrationEnabled, setRegistrationEnabled] = useState(false);
  const [guestEnabled, setGuestEnabled] = useState(false);
  const [authEpoch, setAuthEpoch] = useState(0);
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [editingName, setEditingName] = useState("");
  const [profileMsg, setProfileMsg] = useState("");

  const [tab, setTab] = useState("dashboard");
  const [health, setHealth] = useState(null);
  const [universe, setUniverse] = useState(null);
  const [bootError, setBootError] = useState("");

  const [question, setQuestion] = useState("");
  const [tickers, setTickers] = useState([]);
  const [years, setYears] = useState([]);
  const [mode, setMode] = useState("agentic");
  const [pendingPrompt, setPendingPrompt] = useState(null);
  const [filingScope, setFilingScope] = useState(null);
  const [memoDraft, setMemoDraft] = useState(null);

  const sessionGenRef = useRef(0);
  const profileRef = useRef(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage access errors
    }
  }, [theme]);

  useEffect(() => {
    const onDocClick = (e) => {
      if (profileRef.current && !profileRef.current.contains(e.target)) {
        setProfileMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const toggleTheme = () => setTheme((t) => (t === "dark" ? "light" : "dark"));

  const resetPrivateState = () => {
    sessionGenRef.current += 1;
    setCsrfToken("");
    setUser(null);
    setUniverse(null);
    setFilingScope(null);
    setMemoDraft(null);
    setPendingPrompt(null);
    setQuestion("");
    setProfileMenuOpen(false);
    setTab("dashboard");
  };

  useEffect(() => {
    setUnauthorizedHandler(() => {
      resetPrivateState();
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getAuthConfig().catch(() => ({ registration_enabled: false, guest_enabled: false })), getMe().catch(() => null)])
      .then(([cfg, me]) => {
        if (cancelled) return;
        setRegistrationEnabled(Boolean(cfg?.registration_enabled));
        setGuestEnabled(Boolean(cfg?.guest_enabled));
        if (me?.user) {
          setCsrfToken(me.csrf_token);
          setUser(me.user);
          setEditingName(me.user.display_name || "");
        }
        setAuthReady(true);
      })
      .catch(() => {
        if (!cancelled) setAuthReady(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!user) return;
    const gen = sessionGenRef.current;
    setBootError("");
    Promise.all([getHealth(), getUniverse().catch(() => null)])
      .then(([h, u]) => {
        if (gen !== sessionGenRef.current) return;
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
        if (gen === sessionGenRef.current) {
          setBootError(err.message || "Unable to connect to FinSight API.");
        }
      });
  }, [user, authEpoch]);

  const handleAuthenticated = (authRes) => {
    sessionGenRef.current += 1;
    setCsrfToken(authRes.csrf_token);
    setUser(authRes.user);
    setEditingName(authRes.user?.display_name || "");
    setAuthEpoch((e) => e + 1);
    setTab("dashboard");
  };

  const handleLogout = async () => {
    try {
      await logoutAccount();
    } catch {
      // Clear local session state even if cookie already expired
    } finally {
      resetPrivateState();
    }
  };

  const handleSaveProfileName = async (e) => {
    e.preventDefault();
    if (!editingName.trim()) return;
    setProfileMsg("");
    try {
      const res = await updateProfile({ display_name: editingName.trim() });
      setUser(res.user);
      setProfileMsg("Saved");
    } catch (err) {
      setProfileMsg(err.message || "Failed");
    }
  };

  const handleLaunchPrompt = (promptObj) => {
    setFilingScope(null);
    setQuestion(promptObj.question);
    if (promptObj.tickers?.length) setTickers(promptObj.tickers);
    if (promptObj.years?.length) setYears(promptObj.years);
    setPendingPrompt({ ...promptObj, nonce: Date.now() });
    setTab("assistant");
  };

  const handleOpenFilingAssistant = (filing) => {
    setFilingScope({
      doc_id: filing.doc_id,
      ticker: filing.ticker,
      company: filing.company,
      year: filing.year,
      period_end: filing.period_end,
      source_url: filing.source_url,
    });
    setTickers([filing.ticker]);
    setYears([filing.year]);
    setQuestion("");
    setPendingPrompt(null);
    setTab("assistant");
  };

  const handleCreateComparisonMemo = ({ tickers: selTickers, years: selYears }) => {
    const trimmedTickers = (selTickers || []).slice(0, 2);
    const trimmedYears = (selYears || []).slice(-3);
    const clampedNotice =
      (selTickers || []).length > 2
        ? `Peer Comparison Brief supports 2 companies cleanly; pre-selected ${trimmedTickers.join(" vs ")}.`
        : "";
    setMemoDraft({
      tickers: trimmedTickers,
      years: trimmedYears,
      title: `${trimmedTickers.join(" vs ")} Financial Comparison`,
      notice: clampedNotice,
    });
    setTab("memos");
  };

  const handleCreateMemoFromResult = (res, qText) => {
    const resTickers = (res.scope?.tickers || []).slice(0, 2);
    const resYears = (res.scope?.fiscal_years || []).slice(-3);
    setMemoDraft({
      tickers: resTickers,
      years: resYears,
      title: `${resTickers.join(" & ")} Research Brief`,
      notes: qText ? `Research Question: ${qText}` : "",
      source_request_id: res.request_id,
    });
    setTab("memos");
  };

  if (!authReady) {
    return (
      <div className="auth-right" style={{ minHeight: "100vh" }}>
        <div className="panel loading-panel">
          <div className="spinner" aria-hidden="true" />
          <span>Verifying FinSight AI session...</span>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <LoginPage
        registrationEnabled={registrationEnabled}
        guestEnabled={guestEnabled}
        theme={theme}
        onToggleTheme={toggleTheme}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  const activeTabMeta = TABS.find((t) => t.id === tab) || TABS[0];
  const todayStr = new Date().toLocaleDateString("en-US");

  return (
    <div className="app-shell">
      <aside className="sidebar-rail" aria-label="Primary Workspace Navigation">
        <div className="rail-top-row">
          <button
            type="button"
            className="rail-white-logo"
            onClick={() => setTab("dashboard")}
            title="FinSight AI — Analyst Dashboard"
          >
            <BrandShieldIcon size={20} />
          </button>
          <ChevronRight size={13} style={{ color: "#64748b" }} />
        </div>

        <nav className="rail-nav">
          {TABS.map(({ id, tooltip, Icon }) => (
            <button
              key={id}
              type="button"
              className={`rail-icon-btn ${tab === id ? "rail-icon-btn-active" : ""}`}
              data-tooltip={tooltip}
              onClick={() => setTab(id)}
              aria-label={tooltip}
              aria-current={tab === id ? "page" : undefined}
            >
              <Icon size={18} strokeWidth={1.8} />
            </button>
          ))}
        </nav>

        <div className="rail-bottom">
          <button
            type="button"
            className="rail-icon-btn"
            data-tooltip="Logout"
            onClick={handleLogout}
            aria-label="Logout"
          >
            <LogOut size={18} strokeWidth={1.8} />
          </button>
        </div>
      </aside>

      <div className="workspace-frame">
        <header className="topbar">
          <div className="topbar-inner">
            <h1 className="topbar-display-title">{activeTabMeta.label}</h1>

            <div className="topbar-user-block">
              <div className="topbar-greeting">
                <strong>Hello, {user.display_name || user.email}</strong>
                <span>{todayStr} · {universe?.snapshot || "connecting"}</span>
              </div>

              <div className="profile-anchor" ref={profileRef}>
                <button
                  type="button"
                  className="topbar-sun-avatar"
                  onClick={() => {
                    setProfileMenuOpen((o) => !o);
                    setProfileMsg("");
                  }}
                  title="Account & Theme Settings"
                  aria-label="Account & Theme Settings"
                >
                  {(user.display_name || user.email || "U")[0].toUpperCase()}
                </button>
                {profileMenuOpen && (
                  <div className="profile-popover">
                    <div className="profile-meta">
                      <strong>{user.display_name}</strong>
                      <span className="muted-copy">{user.is_guest ? "Temporary guest workspace" : user.email}</span>
                    </div>
                    {!user.is_guest && <form onSubmit={handleSaveProfileName} className="inline-pills">
                      <input
                        type="text"
                        className="text-input"
                        value={editingName}
                        onChange={(e) => setEditingName(e.target.value)}
                        placeholder="Display name"
                      />
                      <button type="submit" className="btn btn-secondary btn-sm">Save</button>
                    </form>}
                    {profileMsg && <span className="muted-copy">{profileMsg}</span>}
                    <button type="button" className="btn btn-secondary btn-sm" onClick={toggleTheme}>
                      {theme === "dark" ? <Sun size={13} /> : <Moon size={13} />}
                      {theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
                    </button>
                    <button type="button" className="btn btn-danger-outline btn-sm" onClick={handleLogout}>
                      <LogOut size={13} />
                      Logout
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>
        </header>

        <main className="main-container">
          {user.is_guest && (
            <div className="alert alert-info no-print" style={{ marginBottom: "12px" }} role="status">
              <strong>Guest workspace:</strong> Expires at {new Date(user.guest_expires_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}. Up to 60 write or research actions. Export anything you want to keep; do not enter confidential information.
            </div>
          )}
          {universe && (
            <div className={`alert no-print ${universe.kind === "sec" ? "alert-info" : "alert-warning"}`} style={{ marginBottom: "12px" }} role="status">
              <strong>{datasetLabel(universe.kind)}:</strong> {datasetNotice(universe.kind)}
            </div>
          )}
          {bootError && (
            <div className="alert alert-danger" style={{ marginBottom: "16px" }}>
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
              pendingPrompt={pendingPrompt}
              onClearPendingPrompt={() => setPendingPrompt(null)}
              filingScope={filingScope}
              onExitFilingScope={() => setFilingScope(null)}
              onCreateMemoFromResult={handleCreateMemoFromResult}
              authEpoch={authEpoch}
            />
          )}

          {tab === "analytics" && (
            <AnalyticsTab key={`analytics-${authEpoch}`} universe={universe} onCreateComparisonMemo={handleCreateComparisonMemo} />
          )}
          {tab === "sources" && <SourcesTab universe={universe} onAskAboutFiling={handleOpenFilingAssistant} />}
          {tab === "screener" && <RiskScreenerTab key={`screener-${authEpoch}`} universe={universe} />}
          {tab === "memos" && (
            <ResearchMemosTab
              key={`memos-${authEpoch}`}
              universe={universe}
              memoDraft={memoDraft}
              onClearMemoDraft={() => setMemoDraft(null)}
            />
          )}
          {tab === "evaluation" && <EvaluationTab />}
        </main>
      </div>
    </div>
  );
}
