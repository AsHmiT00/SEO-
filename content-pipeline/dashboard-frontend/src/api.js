const BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    // Required so the httpOnly session cookie is actually sent/received --
    // without this, every request looks logged-out even right after login.
    credentials: "include",
    ...options,
  });
  if (res.status === 401) {
    // Session missing/expired -- let the caller (App.jsx) know so it can
    // drop back to the login screen instead of showing a confusing error
    // on whatever page happened to be open.
    const err = new Error("Not authenticated");
    err.isAuthError = true;
    throw err;
  }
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

export async function login(username, password) {
  return (
    await request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    })
  ).json();
}

export async function logout() {
  return (await request("/auth/logout", { method: "POST" })).json();
}

export async function getMe() {
  return (await request("/auth/me")).json();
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

export async function createSiteAudit({ urls, primaryUrl, labels, batchLabel }) {
  return (
    await request("/site-audits", {
      method: "POST",
      body: JSON.stringify({
        urls,
        primary_url: primaryUrl || null,
        labels: labels || null,
        batch_label: batchLabel || null,
      }),
    })
  ).json();
}

export async function getSiteAudit(jobId) {
  return (await request(`/site-audits/${jobId}`)).json();
}