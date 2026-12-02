import { useEffect, useState } from "react";
import { getSiteAudit } from "../api.js";

function scoreClass(score) {
  if (score >= 80) return "score-good";
  if (score >= 60) return "score-mid";
  return "score-bad";
}

function ResultRow({ result, serviceBaseUrl }) {
  if (!result.success) {
    return (
      <div className="audit-row audit-row-error">
        <span className={`role-tag role-${result.role}`}>{result.role}</span>
        <span className="audit-url">{result.url}</span>
        <span className="audit-error">{result.error || "Failed"}</span>
      </div>
    );
  }

  return (
    <div className="audit-row">
      <span className={`role-tag role-${result.role}`}>{result.role}</span>
      <span className="audit-url">{result.url}</span>
      <span className={`audit-score ${scoreClass(result.score)}`}>
        {result.score} · {result.grade}
      </span>
      <span className="audit-links">
        <a href={`${serviceBaseUrl}${result.html}`} target="_blank" rel="noreferrer">
          HTML
        </a>
        <a href={`${serviceBaseUrl}${result.pdf}`} target="_blank" rel="noreferrer">
          PDF
        </a>
        <a href={`${serviceBaseUrl}${result.json}`} target="_blank" rel="noreferrer">
          JSON
        </a>
      </span>
    </div>
  );
}

export default function SiteAuditResults({ jobId, onClose }) {
  const [job, setJob] = useState(null);
  const [pollError, setPollError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    let timer;

    async function poll() {
      try {
        const data = await getSiteAudit(jobId);
        if (cancelled) return;
        setJob(data);
        if (data.status === "running") {
          timer = setTimeout(poll, 3000);
        }
      } catch (err) {
        if (!cancelled) setPollError(err.message);
      }
    }

    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [jobId]);

  const status = job?.status || "running";
  const results = job?.result?.results || [];

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className="modal modal-wide" onMouseDown={(e) => e.stopPropagation()}>
        <h2>Website analysis</h2>

        {pollError && <div className="error-text">{pollError}</div>}

        {status === "running" && (
          <div className="audit-status-running">
            <span className="status-dot pulse" />
            Crawling and analyzing sites… this can take a minute or two per
            batch.
          </div>
        )}

        {status === "error" && (
          <div className="error-text">{job.error}</div>
        )}

        {status === "done" && (
          <>
            <div className="audit-summary">
              {job.result.succeeded} of {job.result.total} sites analyzed
              successfully
              {job.result.failed > 0 ? ` · ${job.result.failed} failed` : ""}.
            </div>
            <div className="audit-results">
              {results.map((r) => (
                <ResultRow key={r.url} result={r} serviceBaseUrl={job.service_base_url} />
              ))}
            </div>
          </>
        )}

        <div className="modal-actions">
          <button type="button" className="btn" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
