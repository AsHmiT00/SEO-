import Icon from "./Icon.jsx";
import StatusTag from "./StatusTag.jsx";

export default function Dashboard({ runs, onSelectRun, onNewRun, onSiteAudit }) {
  const total = runs.length;
  const completed = runs.filter((r) => r.status === "completed").length;
  const awaiting = runs.filter((r) => r.status === "awaiting_approval").length;
  const inProgress = runs.filter(
    (r) => r.status === "running" || r.status === "pending"
  ).length;
  const failed = runs.filter(
    (r) => r.status === "failed" || r.status === "rejected"
  ).length;

  const recent = runs.slice(0, 6);

  return (
    <>
      <div className="page-header">
        <div>
          <h2>Dashboard</h2>
          <p>A snapshot of your content pipeline, right now.</p>
        </div>
      </div>

      <div className="stat-grid">
        <div className="stat-card">
          <span className="stat-label">Total runs</span>
          <span className="stat-value">{total}</span>
        </div>
        <div className="stat-card accent-primary">
          <span className="stat-label">In progress</span>
          <span className="stat-value">{inProgress}</span>
        </div>
        <div className="stat-card accent-warning">
          <span className="stat-label">Awaiting approval</span>
          <span className="stat-value">{awaiting}</span>
        </div>
        <div className="stat-card accent-success">
          <span className="stat-label">Completed</span>
          <span className="stat-value">{completed}</span>
        </div>
        {failed > 0 && (
          <div className="stat-card accent-error">
            <span className="stat-label">Failed / rejected</span>
            <span className="stat-value">{failed}</span>
          </div>
        )}
      </div>

      <div className="dashboard-grid">
        <div className="board-panel-wrap">
          <div className="board-header" style={{ gridTemplateColumns: "110px 1fr 150px" }}>
            <span>Run</span>
            <span>Topic</span>
            <span>Status</span>
          </div>
          {recent.length === 0 && (
            <div className="empty-board">
              No runs yet. Start one to see it appear here.
            </div>
          )}
          {recent.map((run) => (
            <div
              key={run.run_id}
              className="board-row"
              style={{ gridTemplateColumns: "110px 1fr 150px" }}
              onClick={() => onSelectRun(run.run_id)}
            >
              <span className="run-id">{run.run_id}</span>
              <span className="run-topic">
                {run.topic}
                <span className="page-type">{run.page_type.replaceAll("_", " ")}</span>
              </span>
              <StatusTag status={run.status} />
            </div>
          ))}
        </div>

        <div>
          <button className="action-card primary" onClick={onNewRun}>
            <div className="action-icon">
              <Icon name="auto_awesome" size={24} />
            </div>
            <h4>Create new content</h4>
            <p>Start the AI content pipeline for a new topic.</p>
          </button>

          <button className="action-card secondary" onClick={onSiteAudit}>
            <div className="action-icon">
              <Icon name="query_stats" size={24} />
            </div>
            <h4>Run SEO audit</h4>
            <p>Analyze technical SEO for your site and competitors.</p>
          </button>
        </div>
      </div>
    </>
  );
}
