import { useEffect, useState, useCallback, useMemo } from "react";
import Icon from "./components/Icon.jsx";
import RunBoard from "./components/RunBoard.jsx";
import RunDetail from "./components/RunDetail.jsx";
import NewRunModal from "./components/NewRunModal.jsx";
import SiteAuditModal from "./components/SiteAuditModal.jsx";
import SiteAuditResults from "./components/SiteAuditResults.jsx";
import Dashboard from "./components/Dashboard.jsx";
import LoginPage from "./components/LoginPage.jsx";
import { listRuns, getRun, getMe, logout } from "./api.js";

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: "dashboard" },
  { id: "runs", label: "Runs", icon: "play_circle" },
  { id: "seo", label: "SEO Audits", icon: "search_check" },
  { id: "batches", label: "Batches", icon: "layers", soon: true },
  { id: "settings", label: "Settings", icon: "settings", soon: true },
];

export default function App() {
  const [authChecked, setAuthChecked] = useState(false);
  const [user, setUser] = useState(null);

  const [view, setView] = useState("dashboard");
  const [runs, setRuns] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [search, setSearch] = useState("");

  const [showModal, setShowModal] = useState(false);
  const [showSiteAuditModal, setShowSiteAuditModal] = useState(false);
  const [siteAuditJobId, setSiteAuditJobId] = useState(null);

  // Check for an existing session once on load (e.g. the person refreshed
  // the page but their session cookie is still valid) before deciding
  // whether to show the app or the login screen.
  useEffect(() => {
    getMe()
      .then((u) => setUser(u))
      .catch(() => setUser(null))
      .finally(() => setAuthChecked(true));
  }, []);

  const refreshRuns = useCallback(async () => {
    try {
      setRuns(await listRuns());
    } catch (err) {
      if (err.isAuthError) {
        setUser(null); // session expired mid-use -- drop back to login
      }
      /* otherwise: transient network hiccup -- next poll will retry */
    }
  }, []);

  const refreshDetail = useCallback(async (id) => {
    if (!id) return;
    try {
      setDetail(await getRun(id));
    } catch (err) {
      if (err.isAuthError) {
        setUser(null);
      }
      /* otherwise: run may have just been created; next poll will retry */
    }
  }, []);

  useEffect(() => {
    if (!user) return;
    refreshRuns();
    const t = setInterval(refreshRuns, 3000);
    return () => clearInterval(t);
  }, [user, refreshRuns]);

  useEffect(() => {
    if (!user || !selectedId) return;
    refreshDetail(selectedId);
    const t = setInterval(() => refreshDetail(selectedId), 2000);
    return () => clearInterval(t);
  }, [user, selectedId, refreshDetail]);

  async function handleLogout() {
    try {
      await logout();
    } finally {
      setUser(null);
    }
  }

  const selectedSummary = runs.find((r) => r.run_id === selectedId) || null;

  const filteredRuns = useMemo(() => {
    if (!search.trim()) return runs;
    const q = search.trim().toLowerCase();
    return runs.filter(
      (r) =>
        r.run_id.toLowerCase().includes(q) ||
        r.topic.toLowerCase().includes(q) ||
        r.page_type.toLowerCase().includes(q)
    );
  }, [runs, search]);

  function goToRun(runId) {
    setSelectedId(runId);
    setView("runs");
  }

  // Avoid flashing the login page for a moment before the session check
  // resolves -- and avoid flashing the app before we know the person is
  // actually logged in.
  if (!authChecked) return null;
  if (!user) return <LoginPage onLoggedIn={setUser} />;

  return (
    <div className="app-shell">
      <aside className="sidenav">
        <div className="sidenav-brand">
          <div className="brand">ContentOps</div>
          <div className="brand-sub">TiquetesDeVuelos.com</div>
        </div>
        <nav className="sidenav-nav">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              className={`sidenav-link ${view === item.id ? "active" : ""}`}
              disabled={item.soon}
              onClick={() => !item.soon && setView(item.id)}
            >
              <Icon name={item.icon} size={20} filled={view === item.id} />
              <span>{item.label}</span>
              {item.soon && <span className="soon">Soon</span>}
            </button>
          ))}
        </nav>
        <div className="sidenav-user">
          <span className="sidenav-username">{user.username}</span>
          <button className="sidenav-logout" onClick={handleLogout}>
            <Icon name="logout" size={18} />
            Log out
          </button>
        </div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <div className="topbar-search">
            <Icon name="search" size={18} />
            <input
              type="text"
              placeholder="Search runs by topic or ID…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onFocus={() => view !== "runs" && setView("runs")}
            />
          </div>
          <div className="topbar-actions">
            <button
              className="btn new-run-btn-secondary"
              onClick={() => setShowSiteAuditModal(true)}
            >
              <Icon name="query_stats" size={18} />
              Run SEO audit
            </button>
            <button className="btn new-run-btn" onClick={() => setShowModal(true)}>
              <Icon name="add" size={18} />
              New run
            </button>
          </div>
        </header>

        <main className="content">
          {view === "dashboard" && (
            <Dashboard
              runs={runs}
              onSelectRun={goToRun}
              onNewRun={() => setShowModal(true)}
              onSiteAudit={() => setShowSiteAuditModal(true)}
            />
          )}

          {view === "runs" && (
            <>
              <div className="page-header">
                <div>
                  <h2>Runs Pipeline</h2>
                  <p>Monitor and manage your active content generation workflows.</p>
                </div>
              </div>
              <div className="runs-layout">
                <div className="board-panel-wrap">
                  <RunBoard runs={filteredRuns} selectedId={selectedId} onSelect={setSelectedId} />
                </div>
                <div className="detail-panel-wrap">
                  <RunDetail
                    summary={selectedSummary}
                    state={detail}
                    onChanged={() => {
                      refreshRuns();
                      refreshDetail(selectedId);
                    }}
                  />
                </div>
              </div>
            </>
          )}

          {view === "seo" && (
            <>
              <div className="page-header">
                <div>
                  <h2>SEO Audit Management</h2>
                  <p>Crawl and score your site against competitors, on demand.</p>
                </div>
              </div>
              <div className="action-card secondary" style={{ maxWidth: 480 }}>
                <div className="action-icon">
                  <Icon name="search_insights" size={28} />
                </div>
                <h4>Analyze a website</h4>
                <p>
                  Paste your site plus any competitor URLs to run title,
                  meta, heading, image, link, content, schema, and keyword
                  analysis on each.
                </p>
                <button
                  className="btn new-run-btn"
                  style={{ marginTop: 16 }}
                  onClick={() => setShowSiteAuditModal(true)}
                >
                  <Icon name="query_stats" size={18} />
                  Start analysis
                </button>
              </div>
              <p style={{ color: "var(--text-secondary)", fontSize: 13, marginTop: 16 }}>
                Past results aren't listed here yet — each analysis opens a
                results panel with live scores and report links when it
                completes. A saved history view is a natural next addition
                (see project handoff).
              </p>
            </>
          )}

          {(view === "batches" || view === "settings") && (
            <div className="placeholder-view">
              <Icon name={view === "batches" ? "layers" : "settings"} />
              <p>
                {view === "batches" ? "Batches" : "Settings"} isn't built yet
                — coming in a future iteration.
              </p>
            </div>
          )}
        </main>
      </div>

      {showModal && (
        <NewRunModal
          onClose={() => setShowModal(false)}
          onCreated={(runId) => {
            setShowModal(false);
            goToRun(runId);
            refreshRuns();
          }}
        />
      )}

      {showSiteAuditModal && (
        <SiteAuditModal
          onClose={() => setShowSiteAuditModal(false)}
          onStarted={(jobId) => {
            setShowSiteAuditModal(false);
            setSiteAuditJobId(jobId);
          }}
        />
      )}

      {siteAuditJobId && (
        <SiteAuditResults
          jobId={siteAuditJobId}
          onClose={() => setSiteAuditJobId(null)}
        />
      )}
    </div>
  );
}