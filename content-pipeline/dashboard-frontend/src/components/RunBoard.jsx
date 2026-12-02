import StatusTag from "./StatusTag.jsx";

export default function RunBoard({ runs, selectedId, onSelect }) {
  if (runs.length === 0) {
    return (
      <div className="empty-board">
        No runs match. Start one with "New run" to see it appear here,
        moving through research, drafting, and review in real time.
      </div>
    );
  }

  return (
    <div>
      <div className="board-header">
        <span>Run</span>
        <span>Topic</span>
        <span>Status</span>
      </div>
      {runs.map((run) => (
        <div
          key={run.run_id}
          className={`board-row ${run.run_id === selectedId ? "selected" : ""}`}
          onClick={() => onSelect(run.run_id)}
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
  );
}
