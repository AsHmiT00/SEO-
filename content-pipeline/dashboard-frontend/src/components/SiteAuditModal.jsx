import { useState } from "react";
import { createSiteAudit } from "../api.js";

function parseUrls(text) {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

export default function SiteAuditModal({ onClose, onStarted }) {
  const [ourSite, setOurSite] = useState("");
  const [competitors, setCompetitors] = useState("");
  const [batchLabel, setBatchLabel] = useState("");
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);

    const competitorUrls = parseUrls(competitors);
    const site = ourSite.trim();
    const urls = site ? [site, ...competitorUrls] : competitorUrls;

    if (urls.length === 0) {
      setError("Add at least one URL to analyze.");
      return;
    }

    setSubmitting(true);
    try {
      const job = await createSiteAudit({
        urls,
        primaryUrl: site || null,
        batchLabel: batchLabel || null,
      });
      onStarted(job.job_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className="modal" onMouseDown={(e) => e.stopPropagation()}>
        <h2>Analyze website</h2>
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>Your site (optional, marked as primary)</label>
            <input
              value={ourSite}
              onChange={(e) => setOurSite(e.target.value)}
              placeholder="https://tiquetesdevuelos.com/vuelos/buenos-aires-lima"
            />
          </div>
          <div className="field">
            <label>Competitor URLs (one per line)</label>
            <textarea
              className="notes"
              rows={5}
              value={competitors}
              onChange={(e) => setCompetitors(e.target.value)}
              placeholder={
                "https://competitor1.com/vuelos/buenos-aires-lima\n" +
                "https://competitor2.com/flights/bue-lim"
              }
            />
          </div>
          <div className="field">
            <label>Batch label (optional)</label>
            <input
              value={batchLabel}
              onChange={(e) => setBatchLabel(e.target.value)}
              placeholder="BUE-LIM route comparison"
            />
          </div>
          {error && <div className="error-text">{error}</div>}
          <div className="modal-actions">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-amber" disabled={submitting}>
              {submitting ? "Starting…" : "Analyze"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
