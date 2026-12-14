/**
 * api/client.js
 * Centralised API client for all backend calls.
 * Base URL comes from the Vite proxy in dev and same-origin in production.
 */

const BASE = "/api";

async function request(method, path, body) {
  const opts = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body !== undefined) opts.body = JSON.stringify(body);

  const res = await fetch(`${BASE}${path}`, opts);

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = err.detail || err.message || detail;
    } catch {}
    throw new ApiError(detail, res.status);
  }

  // 204 No Content
  if (res.status === 204) return null;
  return res.json();
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

// ── Endpoints ────────────────────────────────────────────────────────────────

export const api = {
  /** Liveness check */
  health: () => request("GET", "/health"),

  /** Static config options (journals, page lengths, …) */
  configOptions: () => request("GET", "/config/options"),

  /** Provider + job stats */
  systemStatus: () => request("GET", "/system/status"),

  /**
   * Analyse a GitHub repo (sync, ~5–30 s).
   * @param {string} url
   * @param {string|null} branch
   */
  analyze: (url, branch = null) =>
    request("POST", "/analyze", { url, branch }),

  /** Start an async generation job. Returns { job_id, status }. */
  createJob: (payload) => request("POST", "/jobs", payload),

  /** List all jobs */
  listJobs: () => request("GET", "/jobs"),

  /** Poll a single job */
  getJob: (jobId) => request("GET", `/jobs/${jobId}`),

  /** Delete a job record */
  deleteJob: (jobId) => request("DELETE", `/jobs/${jobId}`),

  /**
   * Returns the URL to trigger a file download — use as <a href> or window.open.
   * @param {string} jobId
   * @param {'pdf'|'tex'} fmt
   */
  downloadUrl: (jobId, fmt) => `${BASE}/jobs/${jobId}/download/${fmt}`,
};

export default api;
