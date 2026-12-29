import React, { useState } from "react";
import {
  Bookmark,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  DollarSign,
  ExternalLink,
  Globe2,
  MapPin,
  Sparkles,
  ThumbsDown,
} from "lucide-react";
import { useI18n } from "../i18n";
import type { DeepFitAnalysis, DismissReason, Job, JobStatus } from "../types";
import { DismissPopover } from "./DismissPopover";
import { ScoreBreakdown } from "./ScoreBreakdown";

interface Props {
  job: Job;
  onStatusChange: (jobId: string, status: JobStatus) => void;
  onDismiss: (jobId: string, reason: DismissReason) => void;
  onDeepFit: (jobId: string) => Promise<DeepFitAnalysis | null>;
}

export const JobCard: React.FC<Props> = ({ job, onStatusChange, onDismiss, onDeepFit }) => {
  const { t } = useI18n();
  const [expanded, setExpanded] = useState(false);
  const [showDismiss, setShowDismiss] = useState(false);
  const [deepLoading, setDeepLoading] = useState(false);
  const [deepError, setDeepError] = useState("");
  const [localAnalysis, setLocalAnalysis] = useState<DeepFitAnalysis | null>(job.llm_analysis);

  const analysis = localAnalysis || job.llm_analysis;

  const tierStyle =
    job.latam_tier === "confirmed"
      ? { bg: "var(--success-soft)", fg: "var(--success)", label: t.latam.confirmed }
      : job.latam_tier === "likely"
        ? { bg: "var(--warning-soft)", fg: "var(--warning)", label: t.latam.likely }
        : { bg: "var(--danger-soft)", fg: "var(--danger)", label: t.latam.excluded };

  const scoreVal = job.score ? Math.round(job.score.total) : null;
  const scoreColor =
    scoreVal === null
      ? "var(--text-muted)"
      : scoreVal >= 75
        ? "var(--success)"
        : scoreVal >= 55
          ? "var(--accent)"
          : "var(--warning)";

  const formatSalary = () => {
    if (job.salary_min && job.salary_max) {
      return `${job.salary_currency || "USD"} ${Math.round(job.salary_min / 1000)}k–${Math.round(job.salary_max / 1000)}k`;
    }
    if (job.salary_annual_usd) {
      return `~$${Math.round(job.salary_annual_usd / 1000)}k USD/yr`;
    }
    return null;
  };

  const salaryLabel = formatSalary();
  const postedDate = job.posted_at ? new Date(job.posted_at).toLocaleDateString() : "";

  const handleDeepFit = async () => {
    setDeepLoading(true);
    setDeepError("");
    setExpanded(true);
    try {
      const res = await onDeepFit(job.id);
      if (res) setLocalAnalysis(res);
    } catch (err) {
      setDeepError(err instanceof Error ? err.message : "Deep Fit failed");
    } finally {
      setDeepLoading(false);
    }
  };

  return (
    <article className="rh-card p-5 space-y-3.5 relative">
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        {/* Left: Title, Company & Badges */}
        <div className="space-y-2 flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-0.5 rounded-full"
              style={{ backgroundColor: tierStyle.bg, color: tierStyle.fg }}
            >
              <Globe2 className="h-3.5 w-3.5" />
              {tierStyle.label}
            </span>

            <span
              className="text-xs px-2 py-0.5 rounded-full font-medium capitalize"
              style={{ backgroundColor: "var(--bg-surface-elevated)", color: "var(--text-secondary)" }}
            >
              {t.domains[job.domain as keyof typeof t.domains] || job.domain}
            </span>

            {job.seniority_detected !== "unspecified" && (
              <span
                className="text-xs px-2 py-0.5 rounded-full font-medium"
                style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
              >
                {t.seniority[job.seniority_detected as keyof typeof t.seniority] || job.seniority_detected}
              </span>
            )}

            {salaryLabel && (
              <span
                className="inline-flex items-center gap-0.5 text-xs font-semibold px-2 py-0.5 rounded-full"
                style={{ backgroundColor: "var(--success-soft)", color: "var(--success)" }}
              >
                <DollarSign className="h-3 w-3" />
                {salaryLabel}
              </span>
            )}
          </div>

          <div>
            <h3 className="text-lg font-bold leading-snug">{job.title}</h3>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm mt-0.5" style={{ color: "var(--text-secondary)" }}>
              <span className="font-semibold" style={{ color: "var(--text-primary)" }}>
                {job.company}
              </span>
              {job.location_raw && (
                <span className="inline-flex items-center gap-1 text-xs">
                  <MapPin className="h-3.5 w-3.5" />
                  {job.location_raw}
                </span>
              )}
              <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                {job.primary_source}
                {job.sources.length > 1 ? ` (+${job.sources.length - 1})` : ""}
                {postedDate ? ` • ${postedDate}` : ""}
              </span>
            </div>
          </div>

          <p className="text-sm line-clamp-2" style={{ color: "var(--text-secondary)" }}>
            {job.description_snippet}
          </p>

          {/* LATAM evidence snippet */}
          {job.latam_evidence.length > 0 && (
            <div className="text-xs" style={{ color: "var(--text-muted)" }}>
              <span className="font-semibold" style={{ color: tierStyle.fg }}>
                {t.latam.evidence}
              </span>{" "}
              {job.latam_evidence[0]}
            </div>
          )}

          {/* Top matched / missing skill pills preview */}
          {job.score && (job.score.matched_skills.length > 0 || job.score.missing_skills.length > 0) && (
            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {job.score.matched_skills.slice(0, 6).map((s) => (
                <span
                  key={`m-${s}`}
                  className="text-xs px-2 py-0.5 rounded-md font-medium"
                  style={{ backgroundColor: "var(--success-soft)", color: "var(--success)" }}
                >
                  ✓ {s}
                </span>
              ))}
              {job.score.missing_skills.slice(0, 3).map((s) => (
                <span
                  key={`x-${s}`}
                  className="text-xs px-2 py-0.5 rounded-md"
                  style={{ backgroundColor: "var(--danger-soft)", color: "var(--danger)" }}
                >
                  − {s}
                </span>
              ))}
            </div>
          )}
        </div>

        {/* Right: Fit Score Ring + Quick Actions */}
        <div className="flex sm:flex-col items-center sm:items-end justify-between gap-3 shrink-0">
          {scoreVal !== null && (
            <div
              className="h-16 w-16 rounded-2xl flex flex-col items-center justify-center border-2"
              style={{
                borderColor: scoreColor,
                backgroundColor: "var(--bg-surface-elevated)",
              }}
            >
              <span className="text-xl font-extrabold leading-none" style={{ color: scoreColor }}>
                {scoreVal}
              </span>
              <span className="text-[10px] uppercase tracking-wider mt-0.5" style={{ color: "var(--text-muted)" }}>
                FIT
              </span>
            </div>
          )}

          <div className="flex items-center gap-1.5 flex-wrap justify-end">
            <a
              href={job.primary_url}
              target="_blank"
              rel="noopener noreferrer"
              className="rh-btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1"
            >
              {t.common.applyExternal}
              <ExternalLink className="h-3.5 w-3.5" />
            </a>

            <button
              onClick={() => onStatusChange(job.id, job.status === "saved" ? "new" : "saved")}
              className="rh-btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 cursor-pointer"
              style={
                job.status === "saved"
                  ? { borderColor: "var(--accent)", color: "var(--accent)" }
                  : undefined
              }
              title={t.feed.saveJob}
            >
              <Bookmark className="h-3.5 w-3.5" />
              <span className="hidden md:inline">{t.feed.saveJob}</span>
            </button>

            <button
              onClick={() => onStatusChange(job.id, "applied")}
              className="rh-btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 cursor-pointer"
              style={
                job.status === "applied"
                  ? { borderColor: "var(--success)", color: "var(--success)" }
                  : undefined
              }
              title={t.feed.markApplied}
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
            </button>

            <div className="relative">
              <button
                onClick={() => setShowDismiss((v) => !v)}
                className="rh-btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 cursor-pointer"
                title={t.feed.dismiss}
              >
                <ThumbsDown className="h-3.5 w-3.5" />
              </button>
              {showDismiss && (
                <div className="absolute right-0 top-10 z-30">
                  <DismissPopover
                    onSelect={(reason) => {
                      setShowDismiss(false);
                      onDismiss(job.id, reason);
                    }}
                    onClose={() => setShowDismiss(false)}
                  />
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Footer actions: Expand Breakdown + On-demand LLM Deep Fit */}
      <div
        className="flex flex-wrap items-center justify-between gap-2 pt-2.5 border-t"
        style={{ borderColor: "var(--border-subtle)" }}
      >
        <button
          onClick={() => setExpanded((v) => !v)}
          className="text-xs font-semibold inline-flex items-center gap-1 cursor-pointer"
          style={{ color: "var(--accent)" }}
        >
          {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          {expanded ? t.feed.hideBreakdown : t.feed.scoreBreakdown}
        </button>

        <button
          onClick={handleDeepFit}
          disabled={deepLoading}
          className="text-xs font-semibold inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg cursor-pointer transition"
          style={{
            backgroundColor: "var(--accent-soft)",
            color: "var(--accent)",
          }}
        >
          <Sparkles className="h-3.5 w-3.5" />
          {deepLoading ? t.feed.deepFitLoading : t.feed.deepFitBtn}
        </button>
      </div>

      {expanded && (
        <div className="space-y-4 pt-1">
          {job.score && <ScoreBreakdown score={job.score} />}

          {deepError && (
            <div
              className="text-xs px-3 py-2 rounded-lg"
              style={{ backgroundColor: "var(--danger-soft)", color: "var(--danger)" }}
            >
              {deepError}
            </div>
          )}

          {analysis && (
            <div
              className="p-4 rounded-xl border space-y-3"
              style={{
                backgroundColor: "var(--accent-soft)",
                borderColor: "var(--accent)",
              }}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5" style={{ color: "var(--accent)" }}>
                  <Sparkles className="h-3.5 w-3.5" />
                  Deep Fit Analysis ({analysis.model})
                </div>
              </div>
              <p className="text-sm leading-relaxed">{analysis.summary}</p>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div>
                  <div className="font-semibold mb-1" style={{ color: "var(--success)" }}>
                    {t.feed.strengths}
                  </div>
                  <ul className="space-y-1">
                    {analysis.strengths.map((s, idx) => (
                      <li key={idx}>• {s}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-semibold mb-1" style={{ color: "var(--danger)" }}>
                    {t.feed.gaps}
                  </div>
                  <ul className="space-y-1">
                    {analysis.gaps.map((g, idx) => (
                      <li key={idx}>• {g}</li>
                    ))}
                  </ul>
                </div>
              </div>
              {analysis.pitch_tips.length > 0 && (
                <div className="text-xs">
                  <div className="font-semibold mb-1" style={{ color: "var(--accent)" }}>
                    {t.feed.pitchTips}
                  </div>
                  <ul className="space-y-1">
                    {analysis.pitch_tips.map((p, idx) => (
                      <li key={idx}>• {p}</li>
                    ))}
                  </ul>
                </div>
              )}
              {analysis.latam_assessment && (
                <div className="text-xs pt-2 border-t" style={{ borderColor: "var(--border-subtle)" }}>
                  <span className="font-semibold">{t.feed.latamAssessment}:</span> {analysis.latam_assessment}
                </div>
              )}
            </div>
          )}

          {/* Full job description excerpt + all source links */}
          <div className="rh-card-elevated p-4 space-y-2">
            <div className="text-xs whitespace-pre-line max-h-64 overflow-y-auto leading-relaxed" style={{ color: "var(--text-secondary)" }}>
              {job.description_text}
            </div>
            {job.sources.length > 1 && (
              <div className="flex flex-wrap gap-2 pt-2 border-t" style={{ borderColor: "var(--border-subtle)" }}>
                {job.sources.map((s, idx) => (
                  <a
                    key={idx}
                    href={s.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs underline"
                    style={{ color: "var(--accent)" }}
                  >
                    {s.source}
                  </a>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </article>
  );
};
