const BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res;
}

export async function listRuns() {
  return (await request("/runs")).json();
}

export async function getRun(runId) {
  return (await request(`/runs/${runId}`)).json();
}

export async function createRun(brief) {
  return (
    await request("/runs", { method: "POST", body: JSON.stringify(brief) })
  ).json();
}

export async function approveRun(runId, notes) {
  return (
    await request(`/runs/${runId}/approve`, {
      method: "POST",
      body: JSON.stringify({ notes: notes || null }),
    })
  ).json();
}

export async function rejectRun(runId, notes) {
  return (
    await request(`/runs/${runId}/reject`, {
      method: "POST",
      body: JSON.stringify({ notes: notes || null }),
    })
  ).json();
}

export async function resumeRun(runId) {
  return (await request(`/runs/${runId}/resume`, { method: "POST" })).json();
}

export function docxDownloadUrl(runId) {
  return `${BASE}/runs/${runId}/docx`;
}
