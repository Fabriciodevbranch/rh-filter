export type ThemeName = "dark" | "lavender" | "cozy";
export type Locale = "en" | "pt";
export type LatamTier = "confirmed" | "likely" | "excluded";
export type JobStatus = "new" | "saved" | "applied" | "interviewing" | "offer" | "rejected" | "dismissed";
export type DismissReason =
  | "not_latam"
  | "wrong_skills"
  | "wrong_seniority"
  | "hide_company"
  | "low_comp"
  | "other";

export interface SkillItem {
  name: string;
  normalized: string;
  category: string;
  must_have: boolean;
  proficiency: string;
}

export interface RankingWeights {
  semantic: number;
  skills: number;
  seniority: number;
  freshness: number;
  salary: number;
  negative_penalty: number;
}

export interface Profile {
  id: string;
  name: string;
  is_active: boolean;
  headline: string;
  summary: string;
  domain: string;
  seniority: string;
  years_experience: number | null;
  skills: SkillItem[];
  keywords: string[];
  target_roles: string[];
  languages: string[];
  desired_salary_min: number | null;
  desired_salary_currency: string;
  country: string;
  timezone: string;
  blocked_companies: string[];
  blocked_keywords: string[];
  blocked_skills: string[];
  ranking_weights: RankingWeights;
  pdf_filename: string | null;
  has_retained_pdf: boolean;
  embedding_model: string;
  created_at: string;
  updated_at: string;
}

export interface ScoreBreakdown {
  total: number;
  semantic: number;
  skills: number;
  seniority: number;
  freshness: number;
  salary: number;
  negative_penalty: number;
  matched_skills: string[];
  missing_skills: string[];
  nice_to_have_matched: string[];
  notes: string[];
}

export interface DeepFitAnalysis {
  profile_id: string;
  model: string;
  summary: string;
  strengths: string[];
  gaps: string[];
  pitch_tips: string[];
  latam_assessment: string;
}

export interface JobSourceLink {
  source: string;
  url: string;
  external_id: string;
}

export interface Job {
  id: string;
  title: string;
  company: string;
  location_raw: string;
  remote_type: string;
  domain: string;
  seniority_detected: string;
  min_years_experience: number | null;
  description_snippet: string;
  description_text: string;
  skills_required: string[];
  skills_nice_to_have: string[];
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_annual_usd: number | null;
  latam_tier: LatamTier;
  latam_confidence: number;
  latam_evidence: string[];
  primary_source: string;
  primary_url: string;
  sources: JobSourceLink[];
  posted_at: string | null;
  first_seen_at: string;
  status: JobStatus;
  dismiss_reason: DismissReason | null;
  notes: string;
  applied_at: string | null;
  score: ScoreBreakdown | null;
  llm_analysis: DeepFitAnalysis | null;
}

export interface JobFeedResponse {
  items: Job[];
  total: number;
  active_profile_id: string | null;
  tier_counts: Record<LatamTier, number>;
}

export interface SourceConfig {
  source_key: string;
  display_name: string;
  source_type: "free" | "ats" | "paid";
  description: string;
  enabled: boolean;
  requires_key: boolean;
  has_credentials: boolean;
  masked_credentials: Record<string, string>;
  credential_fields: string[];
  search_queries: string[];
  last_synced_at: string | null;
  last_status: string;
  last_error: string;
  last_fetched_count: number;
}

export interface AtsBoard {
  id: string;
  provider: "greenhouse" | "lever" | "ashby";
  company_name: string;
  slug: string;
  enabled: boolean;
  is_default: boolean;
  last_synced_at: string | null;
  last_job_count: number;
  last_error: string;
}

export interface LlmConfig {
  provider: "" | "gemini" | "openai" | "ollama";
  model_name: string;
  base_url: string;
  enabled: boolean;
  has_api_key: boolean;
  masked_api_key: string;
}

export interface SyncLog {
  id: string;
  started_at: string;
  finished_at: string | null;
  trigger: string;
  status: string;
  jobs_fetched: number;
  jobs_new: number;
  jobs_updated: number;
  source_results: Array<Record<string, unknown>>;
}

export interface HealthInfo {
  status: string;
  app: string;
  embedding_backend: string;
  sync_interval_hours: number;
  scheduler_running: boolean;
}
