import { useState } from "react";
import { createRun } from "../api.js";

const PAGE_TYPES = [
  "route_landing_page",
  "destination_page",
  "airport_guide",
  "travel_blog",
  "airline_page",
  "faq",
  "articulos",
  "noticias",
  "vuelos_baratos",
  "consulta",
  "conserje",
  "contactanos",
  "cuento",
  "asistencia_de_viaje",
  "blog",
  "monaco",
];

const CONTENT_FORMATS = [
  { value: "unstructured", label: "Long-form Article (Unstructured)" },
  { value: "structured", label: "Route Data & Tables (Structured)" },
];

export default function NewRunModal({ onClose, onCreated }) {
  const [form, setForm] = useState({
    topic: "",
    target_keyword: "",
    page_type: PAGE_TYPES[0],
    target_country: "",
    language: "es",
    business_goal: "",
    target_audience: "",
    content_format: CONTENT_FORMATS[0].value,
    origin_iata: "",
    destination_iata: "",
  });
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const update = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const summary = await createRun({
        ...form,
        business_goal: form.business_goal || null,
        target_audience: form.target_audience || null,
      });
      onCreated(summary.run_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className="modal" onMouseDown={(e) => e.stopPropagation()}>
        <h2>Start a new run</h2>
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>Topic</label>
            <input
              value={form.topic}
              onChange={update("topic")}
              placeholder="Flights Buenos Aires to Lima"
              required
            />
          </div>
          <div className="field">
            <label>Target keyword</label>
            <input
              value={form.target_keyword}
              onChange={update("target_keyword")}
              placeholder="vuelos buenos aires lima"
              required
            />
          </div>
          <div className="field-row">
            <div className="field">
              <label>Page type</label>
              <select value={form.page_type} onChange={update("page_type")}>
                {PAGE_TYPES.map((pt) => (
                  <option key={pt} value={pt}>
                    {pt.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Language</label>
              <input value={form.language} onChange={update("language")} required />
            </div>
          </div>
          <div className="field">
            <label>Content Format</label>
            <select value={form.content_format} onChange={update("content_format")}>
              {CONTENT_FORMATS.map((cf) => (
                <option key={cf.value} value={cf.value}>
                  {cf.label}
                </option>
              ))}
            </select>
          </div>
          <div className="field-row">
            <div className="field">
              <label>Origin airport (IATA, optional)</label>
              <input
                type="text"
                maxLength={3}
                placeholder="e.g. BOG"
                value={form.origin_iata}
                onChange={update("origin_iata")}
                style={{ textTransform: "uppercase" }}
              />
            </div>
            <div className="field">
              <label>Destination airport (IATA, optional)</label>
              <input
                type="text"
                maxLength={3}
                placeholder="e.g. MEX"
                value={form.destination_iata}
                onChange={update("destination_iata")}
                style={{ textTransform: "uppercase" }}
              />
            </div>
          </div>
          <p className="field-hint">
            Only needed for route pages -- when set, the pipeline verifies real
            nonstop flights/airlines for this route via a live flight-schedule
            lookup (cached for 30 days). Leave blank for non-route pages;
            pricing is never sourced from this and always stays a hedged
            estimate regardless.
          </p>
          <div className="field">
            <label>Target country</label>
            <input
              value={form.target_country}
              onChange={update("target_country")}
              placeholder="Argentina"
              required
            />
          </div>
          <div className="field">
            <label>Business goal (optional)</label>
            <input
              value={form.business_goal}
              onChange={update("business_goal")}
              placeholder="calls and bookings"
            />
          </div>
          <div className="field">
            <label>Target audience (optional)</label>
            <input
              value={form.target_audience}
              onChange={update("target_audience")}
              placeholder="budget-conscious families"
            />
          </div>
          {error && <div className="error-text">{error}</div>}
          <div className="modal-actions">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-amber" disabled={submitting}>
              {submitting ? "Starting…" : "Start run"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}