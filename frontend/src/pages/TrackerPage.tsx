import React, { useCallback, useEffect, useState } from "react";
import { ExternalLink, RotateCcw, Save } from "lucide-react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import type { Job, JobStatus } from "../types";

const STAGES: Array<"all" | JobStatus> = [
  "all",
  "saved",
  "applied",
  "interviewing",
  "offer",
  "rejected",
  "dismissed",
];

export const TrackerPage: React.FC = () => {
  const { t } = useI18n();
  const [stage, setStage] = useState<"all" | JobStatus>("all");
  const [items, setItems] = useState<Job[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listTracker(stage);
      setItems(res.items);
      setCounts(res.counts);
      const map: Record<string, string> = {};
      res.items.forEach((j) => {
        map[j.id] = j.notes || "";
      });
      setNotesDraft(map);
    } finally {
      setLoading(false);
    }
  }, [stage]);

  useEffect(() => {
    load();
  }, [load]);

  const handleStatus = async (jobId: string, status: JobStatus) => {
    await api.updateTracker(jobId, { status });
    await load();
  };

  const handleSaveNotes = async (jobId: string) => {
    await api.updateTracker(jobId, { notes: notesDraft[jobId] ?? "" });
    await load();
  };

  const totalAll = Object.values(counts).reduce((a, b) => a + b, 0);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">{t.tracker.title}</h1>
        <p className="text-sm mt-0.5" style={{ color: "var(--text-secondary)" }}>
          {t.tracker.subtitle}
        </p>
      </div>

      {/* Stage Tabs */}
      <div className="flex flex-wrap gap-2">
        {STAGES.map((st) => {
          const active = stage === st;
          const cnt = st === "all" ? totalAll : counts[st] || 0;
          const label = t.tracker[st as keyof typeof t.tracker] || st;
          return (
            <button
              key={st}
              onClick={() => setStage(st)}
              className="px-3.5 py-1.5 rounded-full text-xs font-semibold border transition cursor-pointer inline-flex items-center gap-1.5"
              style={{
                backgroundColor: active ? "var(--accent)" : "var(--bg-surface)",
                borderColor: active ? "var(--accent)" : "var(--border-subtle)",
                color: active ? "var(--accent-fg)" : "var(--text-secondary)",
              }}
            >
              <span>{label}</span>
              <span
                className="px-1.5 rounded-full text-[11px]"
                style={{
                  backgroundColor: active ? "rgba(255,255,255,0.22)" : "var(--bg-surface-elevated)",
                }}
              >
                {cnt}
              </span>
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="text-sm" style={{ color: "var(--text-muted)" }}>
          {t.common.loading}
        </div>
      ) : items.length === 0 ? (
        <div className="rh-card p-10 text-center text-sm" style={{ color: "var(--text-secondary)" }}>
          {t.tracker.empty}
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((job) => (
            <div key={job.id} className="rh-card p-5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-bold">{job.title}</h3>
                    {job.score && (
                      <span
                        className="text-xs font-bold px-2 py-0.5 rounded-full"
                        style={{ backgroundColor: "var(--accent-soft)", color: "var(--accent)" }}
                      >
                        FIT {Math.round(job.score.total)}
                      </span>
                    )}
                    {job.dismiss_reason && (
                      <span
                        className="text-xs px-2 py-0.5 rounded-full"
                        style={{ backgroundColor: "var(--danger-soft)", color: "var(--danger)" }}
                      >
                        {t.dismissReasons[job.dismiss_reason]}
                      </span>
                    )}
                  </div>
                  <div className="text-sm" style={{ color: "var(--text-secondary)" }}>
                    {job.company} • {job.location_raw || "Remote"}
                    {job.applied_at ? ` • Applied ${new Date(job.applied_at).toLocaleDateString()}` : ""}
                  </div>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  <select
                    value={job.status}
                    onChange={(e) => handleStatus(job.id, e.target.value as JobStatus)}
                    className="rh-input px-2.5 py-1.5 text-xs font-semibold"
                  >
                    {(["saved", "applied", "interviewing", "offer", "rejected", "dismissed"] as JobStatus[]).map((st) => (
                      <option key={st} value={st}>
                        {t.tracker[st as keyof typeof t.tracker]}
                      </option>
                    ))}
                  </select>

                  {job.status === "dismissed" && (
                    <button
                      onClick={() => handleStatus(job.id, "new")}
                      className="rh-btn-secondary px-2.5 py-1.5 text-xs inline-flex items-center gap-1 cursor-pointer"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      {t.tracker.restore}
                    </button>
                  )}

                  <a
                    href={job.primary_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="rh-btn-primary px-3 py-1.5 text-xs inline-flex items-center gap-1"
                  >
                    {t.common.applyExternal}
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                </div>
              </div>

              <div className="flex flex-col sm:flex-row gap-2">
                <textarea
                  rows={2}
                  value={notesDraft[job.id] ?? ""}
                  onChange={(e) => setNotesDraft({ ...notesDraft, [job.id]: e.target.value })}
                  placeholder={t.tracker.notesPlaceholder}
                  className="rh-input flex-1 px-3 py-2 text-xs"
                />
                <button
                  onClick={() => handleSaveNotes(job.id)}
                  className="rh-btn-secondary px-3 py-2 text-xs inline-flex items-center justify-center gap-1 self-end cursor-pointer"
                >
                  <Save className="h-3.5 w-3.5" />
                  {t.tracker.saveNotes}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
