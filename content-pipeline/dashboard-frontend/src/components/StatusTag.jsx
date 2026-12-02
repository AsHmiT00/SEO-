export const STATUS_LABEL = {
  pending: "Pending",
  running: "Running",
  awaiting_approval: "Awaiting review",
  completed: "Completed",
  failed: "Failed",
  rejected: "Rejected",
};

export default function StatusTag({ status }) {
  return (
    <span className={`status-tag status-${status}`}>
      <span className="status-dot" />
      {STATUS_LABEL[status] || status}
    </span>
  );
}
