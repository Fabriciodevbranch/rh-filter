import type {
  AtsBoard,
  DeepFitAnalysis,
  DismissReason,
  HealthInfo,
  Job,
  JobFeedResponse,
  JobStatus,
  LlmConfig,
  Locale,
  Profile,
  RankingWeights,
  SourceConfig,
  SyncLog,
  ThemeName,
} from "../types";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const data = await resp.json();
      detail = data.detail || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthInfo>("/health"),

  // Preferences
  getPreferences: () => request<{ locale: Locale; theme: ThemeName }>("/settings/preferences"),
  updatePreferences: (body: Partial<{ locale: Locale; theme: ThemeName }>) =>
    request<{ locale: Locale; theme: ThemeName }>("/settings/preferences", {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  // Profiles
  listProfiles: () => request<Profile[]>("/profiles"),
  createProfile: (body: Partial<Profile> & { name: string; raw_text?: string; is_active?: boolean }) =>
    request<Profile>("/profiles", { method: "POST", body: JSON.stringify(body) }),
  uploadPdf: (file: File, name: string, keepRawPdf: boolean, activate = true) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("name", name);
    fd.append("keep_raw_pdf", String(keepRawPdf));
    fd.append("activate", String(activate));
    return request<Profile>("/profiles/upload-pdf", { method: "POST", body: fd });
  },
  updateProfile: (id: string, body: Partial<Profile>) =>
    request<Profile>(`/profiles/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  activateProfile: (id: string) => request<Profile>(`/profiles/${id}/activate`, { method: "POST" }),
  deleteProfile: (id: string) => request<{ deleted: boolean }>(`/profiles/${id}`, { method: "DELETE" }),

  // Jobs
  listJobs: (params: {
    tiers?: string[];
    domain?: string;
    source?: string;
    search?: string;
    min_score?: number;
    min_salary_usd?: number;
    hide_dismissed?: boolean;
    hide_blocked?: boolean;
    weights?: Partial<RankingWeights>;
    limit?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.tiers?.length) qs.set("tiers", params.tiers.join(","));
    if (params.domain && params.domain !== "all") qs.set("domain", params.domain);
    if (params.source && params.source !== "all") qs.set("source", params.source);
    if (params.search) qs.set("search", params.search);
    if (params.min_score) qs.set("min_score", String(params.min_score));
    if (params.min_salary_usd) qs.set("min_salary_usd", String(params.min_salary_usd));
    if (params.hide_dismissed !== undefined) qs.set("hide_dismissed", String(params.hide_dismissed));
    if (params.hide_blocked !== undefined) qs.set("hide_blocked", String(params.hide_blocked));
    if (params.weights) {
      if (params.weights.semantic !== undefined) qs.set("w_semantic", String(params.weights.semantic));
      if (params.weights.skills !== undefined) qs.set("w_skills", String(params.weights.skills));
      if (params.weights.seniority !== undefined) qs.set("w_seniority", String(params.weights.seniority));
      if (params.weights.freshness !== undefined) qs.set("w_freshness", String(params.weights.freshness));
      if (params.weights.salary !== undefined) qs.set("w_salary", String(params.weights.salary));
      if (params.weights.negative_penalty !== undefined) qs.set("w_negative", String(params.weights.negative_penalty));
    }
    if (params.limit) qs.set("limit", String(params.limit));
    return request<JobFeedResponse>(`/jobs?${qs.toString()}`);
  },
  dismissJob: (jobId: string, reason: DismissReason, notes?: string) =>
    request<Job>(`/jobs/${jobId}/dismiss`, { method: "POST", body: JSON.stringify({ reason, notes }) }),
  deepFitAnalysis: (jobId: string, force = false) =>
    request<DeepFitAnalysis>(`/jobs/${jobId}/deep-fit?force=${force}`, { method: "POST" }),

  // Tracker
  listTracker: (status?: string) =>
    request<{ items: Job[]; counts: Record<string, number> }>(
      `/tracker${status && status !== "all" ? `?status=${status}` : ""}`
    ),
  updateTracker: (jobId: string, body: { status?: JobStatus; notes?: string }) =>
    request<Job>(`/tracker/${jobId}`, { method: "PATCH", body: JSON.stringify(body) }),

  // Sources, ATS, LLM, Sync
  listSources: () => request<SourceConfig[]>("/settings/sources"),
  updateSource: (
    sourceKey: string,
    body: { enabled?: boolean; credentials?: Record<string, string>; search_queries?: string[] }
  ) => request<SourceConfig>(`/settings/sources/${sourceKey}`, { method: "PATCH", body: JSON.stringify(body) }),

  listAtsBoards: () => request<AtsBoard[]>("/settings/ats-boards"),
  addAtsBoard: (body: { provider: "greenhouse" | "lever" | "ashby"; company_name: string; slug: string }) =>
    request<AtsBoard>("/settings/ats-boards", { method: "POST", body: JSON.stringify(body) }),
  updateAtsBoard: (id: string, body: { company_name?: string; enabled?: boolean }) =>
    request<AtsBoard>(`/settings/ats-boards/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteAtsBoard: (id: string) => request<{ deleted: boolean }>(`/settings/ats-boards/${id}`, { method: "DELETE" }),

  getLlmConfig: () => request<LlmConfig>("/settings/llm"),
  updateLlmConfig: (body: {
    provider: "" | "gemini" | "openai" | "ollama";
    model_name: string;
    base_url: string;
    api_key?: string;
    enabled: boolean;
  }) => request<LlmConfig>("/settings/llm", { method: "PUT", body: JSON.stringify(body) }),
  testLlm: () => request<{ ok: boolean; message: string }>("/settings/llm/test", { method: "POST" }),

  triggerSync: () => request<SyncLog>("/sync", { method: "POST" }),
  listSyncLogs: () => request<SyncLog[]>("/sync/logs"),
};
