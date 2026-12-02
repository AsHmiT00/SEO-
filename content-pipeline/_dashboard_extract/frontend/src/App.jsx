import { useEffect, useState, useCallback } from "react";
import RunBoard from "./components/RunBoard.jsx";
import RunDetail from "./components/RunDetail.jsx";
import NewRunModal from "./components/NewRunModal.jsx";
import { listRuns, getRun } from "./api.js";

export default function App() {
  const [runs, setRuns] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [showModal, setShowModal] = useState(false);

  const refreshRuns = useCallback(async () => {
    try {
      setRuns(await listRuns());
    } catch {
      /* transient network hiccup -- next poll will retry */
    }
  }, []);

  const refreshDetail = useCallback(async (id) => {
    if (!id) return;
    try {
      setDetail(await getRun(id));
    } catch {
      /* run may have just been created; next poll will retry */
    }
  }, []);

  useEffect(() => {
    refreshRuns();
    const t = setInterval(refreshRuns, 3000);
    return () => clearInterval(t);
  }, [refreshRuns]);

  useEffect(() => {
    if (!selectedId) return;
    refreshDetail(selectedId);
    const t = setInterval(() => refreshDetail(selectedId), 2000);
    return () => clearInterval(t);
  }, [selectedId, refreshDetail]);

  const selectedSummary = runs.find((r) => r.run_id === selectedId) || null;

  return (
    <div className="app-shell">
      <div className="brand-bar">
        <div>
          <div className="brand">
            Content <span>Ops</span>
          </div>
          <div className="brand-sub">TiquetesDeVuelos.com · pipeline board</div>
        </div>
        <button className="new-run-btn" onClick={() => setShowModal(true)}>
          + New run
        </button>
      </div>

      <div className="board-panel">
        <RunBoard runs={runs} selectedId={selectedId} onSelect={setSelectedId} />
      </div>

      <div className="detail-panel">
        <RunDetail
          summary={selectedSummary}
          state={detail}
          onChanged={() => {
            refreshRuns();
            refreshDetail(selectedId);
          }}
        />
      </div>

      {showModal && (
        <NewRunModal
          onClose={() => setShowModal(false)}
          onCreated={(runId) => {
            setShowModal(false);
            setSelectedId(runId);
            refreshRuns();
          }}
        />
      )}
    </div>
  );
}
