import { useState } from "react";
import { approveRun, rejectRun, resumeRun, docxDownloadUrl } from "../api.js";

function pickFinalDraft(state) {
  if (state.qa) return state.qa.revised_draft;
  if (state.humanized) return state.humanized.revised_draft;
  return state.draft;
}

export default function RunDetail({ summary, state, onChanged }) {
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  if (!summary || !state) {
    return (
      <div className="detail-empty">
        Select a run on the left, or start a new one, to see it here.
      </div>
    );
  }

  async function handle(action) {
    setBusy(true);
    setError(null);
    try {
      if (action === "approve") await approveRun(summary.run_id, notes);
      if (action === "reject") await rejectRun(summary.run_id, notes);
      if (action === "resume") await resumeRun(summary.run_id);
      setNotes("");
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const draft = pickFinalDraft(state);
  const doneCount = summary.status === "completed" ? summary.total_stages : summary.current_stage_index;

  return (
    <div>
      <h1 className="detail-title">{summary.topic}</h1>
      <div className="detail-meta">
        {summary.run_id} · {summary.page_type.replaceAll("_", " ")} · {state.brief.target_country} · {state.brief.language}
      </div>

      <div className="progress-track">
        {Array.from({ length: summary.total_stages }).map((_, i) => (
          <div
            key={i}
            className={`progress-seg ${
              i < doneCount ? "done" : i === doneCount && summary.status === "running" ? "current" : ""
            }`}
          />
        ))}
      </div>
      <div className="progress-label">
        {summary.status === "completed"
          ? "All stages complete"
          : summary.current_stage
          ? `Stage ${summary.current_stage_index + 1} of ${summary.total_stages} — ${summary.current_stage}`
          : "Not started"}
      </div>

      {summary.status === "awaiting_approval" && (
        <div className="panel-card">
          <h3>Awaiting your review</h3>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
            {summary.current_stage === "outline_approval"
              ? "Check the title, meta description, slug, and section structure below before the draft is written."
              : "Final humanized, QA-passed article — review before it's ready to publish."}
          </p>
          {state.outline && summary.current_stage === "outline_approval" && (
            <div className="panel-card" style={{ background: "var(--surface-container-low)" }}>
              <div className="draft-title">{state.outline.chosen_title}</div>
              <div className="draft-meta">{state.outline.meta_description}</div>
              <ul style={{ fontSize: 13, lineHeight: 1.7, paddingLeft: 18 }}>
                {state.outline.sections.map((s, i) => (
                  <li key={i}>{s.heading}</li>
                ))}
              </ul>
            </div>
          )}
          <textarea
            className="notes"
            placeholder="Optional notes…"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
          <div className="gate-actions">
            <button className="btn btn-primary" disabled={busy} onClick={() => handle("approve")}>
              Approve
            </button>
            <button className="btn btn-danger" disabled={busy} onClick={() => handle("reject")}>
              Reject
            </button>
          </div>
          {error && <div className="error-text">{error}</div>}
        </div>
      )}

      {summary.status === "failed" && (
        <div className="panel-card">
          <h3>Run failed</h3>
          <p style={{ fontSize: 13, color: "var(--error)" }}>
            {state.history?.length ? state.history[state.history.length - 1].error : "Unknown error"}
          </p>
          <button className="btn btn-amber" disabled={busy} onClick={() => handle("resume")}>
            Retry stage
          </button>
          {error && <div className="error-text">{error}</div>}
        </div>
      )}

      {draft && (
        <div className="panel-card">
          <h3>Draft preview</h3>
          <div className="draft-title">{draft.title}</div>
          <div className="draft-meta">{draft.meta_description}</div>
          <div className="draft-body">{draft.body_markdown}</div>
        </div>
      )}

      {summary.status === "completed" && (
        <div className="panel-card">
          <h3>Export</h3>
          <a className="download-link" href={docxDownloadUrl(summary.run_id)}>
            Download .docx
          </a>
        </div>
      )}

      {state.history?.length > 0 && (
        <div className="panel-card">
          <h3>Stage history</h3>
          <ul className="history-list">
            {state.history.map((h, i) => (
              <li key={i} className={h.status}>
                <span>{h.stage}</span>
                <span>{h.status}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
