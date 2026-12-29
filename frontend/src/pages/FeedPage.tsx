import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw, Search, SlidersHorizontal, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { JobCard } from "../components/JobCard";
import { DEFAULT_WEIGHTS, WeightSliders } from "../components/WeightSliders";
import { useI18n } from "../i18n";
import type { DismissReason, Job, JobStatus, LatamTier, Profile, RankingWeights } from "../types";

interface Props {
  activeProfile: Profile | null;
  onProfileUpdated: () => void;
  onGoToProfiles: () => void;
}

const DOMAINS = ["all", "engineering", "data", "product", "design", "marketing", "sales", "operations", "general"];

export const FeedPage: React.FC<Props> = ({ activeProfile, onProfileUpdated, onGoToProfiles }) => {
  const { t } = useI18n();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [tierCounts, setTierCounts] = useState<Record<LatamTier, number>>({
    confirmed: 0,
    likely: 0,
    excluded: 0,
  });

  const [selectedTiers, setSelectedTiers] = useState<LatamTier[]>(["confirmed"]);
  const [domain, setDomain] = useState("all");
  const [search, setSearch] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [hideBlocked, setHideBlocked] = useState(true);
  const [showWeights, setShowWeights] = useState(false);
  const [weights, setWeights] = useState<RankingWeights>(activeProfile?.ranking_weights || DEFAULT_WEIGHTS);
  const [savingWeights, setSavingWeights] = useState(false);

  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncMsg, setSyncMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (activeProfile?.ranking_weights) {
      setWeights(activeProfile.ranking_weights);
    }
  }, [activeProfile?.id]);

  const fetchFeed = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.listJobs({
        tiers: selectedTiers.length ? selectedTiers : ["confirmed"],
        domain,
        search: search.trim() || undefined,
        min_score: minScore,
        hide_blocked: hideBlocked,
        weights: activeProfile ? weights : undefined,
        limit: 80,
      });
      setJobs(res.items);
      setTotal(res.total);
      setTierCounts(res.tier_counts);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load jobs");
    } finally {
      setLoading(false);
    }
  }, [selectedTiers, domain, search, minScore, hideBlocked, weights, activeProfile]);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchFeed();
    }, 180);
    return () => clearTimeout(timer);
  }, [fetchFeed]);

  const toggleTier = (tier: LatamTier) => {
    setSelectedTiers((prev) => {
      if (prev.includes(tier)) {
        const next = prev.filter((x) => x !== tier);
        return next.length ? next : [tier];
      }
      return [...prev, tier];
    });
  };

  const handleSync = async () => {
    setSyncing(true);
    setSyncMsg("");
    setError("");
    try {
      const log = await api.triggerSync();
      setSyncMsg(`+${log.jobs_new} new / ${log.jobs_fetched} fetched (${log.status})`);
      await fetchFeed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncing(false);
    }
  };

  const handleSaveWeights = async () => {
    if (!activeProfile) return;
    setSavingWeights(true);
    try {
      await api.updateProfile(activeProfile.id, { ranking_weights: weights });
      onProfileUpdated();
    } finally {
      setSavingWeights(false);
    }
  };

  const handleStatusChange = async (jobId: string, status: JobStatus) => {
    const updated = await api.updateTracker(jobId, { status });
    setJobs((prev) => prev.map((j) => (j.id === jobId ? updated : j)));
  };

  const handleDismiss = async (jobId: string, reason: DismissReason) => {
    await api.dismissJob(jobId, reason);
    setJobs((prev) => prev.filter((j) => j.id !== jobId));
    if (reason === "hide_company") {
      onProfileUpdated();
    }
    fetchFeed();
  };

  const handleDeepFit = async (jobId: string) => {
    return api.deepFitAnalysis(jobId);
  };

  return (
    <div className="space-y-5">
      {/* Header Row */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">{t.feed.title}</h1>
          <p className="text-sm mt-0.5" style={{ color: "var(--text-secondary)" }}>
            {t.feed.subtitle}
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={() => setShowWeights((v) => !v)}
            className="rh-btn-secondary px-3 py-2 text-xs inline-flex items-center gap-1.5 cursor-pointer"
            style={showWeights ? { borderColor: "var(--accent)", color: "var(--accent)" } : undefined}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            {t.feed.weightsBtn}
          </button>

          <button
            onClick={handleSync}
            disabled={syncing}
            className="rh-btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? t.common.syncing : t.common.syncNow}
          </button>
        </div>
      </div>

      {/* Onboarding Banner if no active profile */}
      {!activeProfile && (
        <div
          className="rh-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border"
          style={{ backgroundColor: "var(--accent-soft)", borderColor: "var(--accent)" }}
        >
          <div className="flex items-center gap-2.5 text-sm">
            <Sparkles className="h-5 w-5 shrink-0" style={{ color: "var(--accent)" }} />
            <span>{t.common.uploadFirst}</span>
          </div>
          <button onClick={onGoToProfiles} className="rh-btn-primary px-3.5 py-1.5 text-xs shrink-0 cursor-pointer">
            {t.nav.profiles}
          </button>
        </div>
      )}

      {syncMsg && (
        <div
          className="text-xs px-3.5 py-2 rounded-lg font-medium"
          style={{ backgroundColor: "var(--success-soft)", color: "var(--success)" }}
        >
          Sync complete: {syncMsg}
        </div>
      )}

      {error && (
        <div
          className="text-xs px-3.5 py-2 rounded-lg font-medium"
          style={{ backgroundColor: "var(--danger-soft)", color: "var(--danger)" }}
        >
          {error}
        </div>
      )}

      {/* Collapsible Live Weight Sliders */}
      {showWeights && (
        <WeightSliders
          weights={weights}
          onChange={setWeights}
          onSaveToProfile={handleSaveWeights}
          saving={savingWeights}
          canSave={Boolean(activeProfile)}
        />
      )}

      {/* Filter Bar */}
      <div className="rh-card p-4 space-y-3">
        {/* 3-Tier LATAM Pills */}
        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              { id: "confirmed" as LatamTier, label: t.latam.confirmed, color: "var(--success)", soft: "var(--success-soft)" },
              { id: "likely" as LatamTier, label: t.latam.likely, color: "var(--warning)", soft: "var(--warning-soft)" },
              { id: "excluded" as LatamTier, label: t.latam.excluded, color: "var(--danger)", soft: "var(--danger-soft)" },
            ]
          ).map((tier) => {
            const active = selectedTiers.includes(tier.id);
            return (
              <button
                key={tier.id}
                onClick={() => toggleTier(tier.id)}
                className="text-xs font-semibold px-3 py-1.5 rounded-full border transition cursor-pointer inline-flex items-center gap-1.5"
                style={{
                  backgroundColor: active ? tier.soft : "var(--bg-surface-elevated)",
                  borderColor: active ? tier.color : "var(--border-subtle)",
                  color: active ? tier.color : "var(--text-secondary)",
                }}
              >
                <span>{tier.label}</span>
                <span className="px-1.5 py-0.2 rounded-full text-[11px]" style={{ backgroundColor: "var(--bg-surface)" }}>
                  {tierCounts[tier.id] || 0}
                </span>
              </button>
            );
          })}
        </div>

        {/* Search + Domain + Min Score */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
          <div className="md:col-span-5 relative">
            <Search className="h-4 w-4 absolute left-3 top-1/2 -translate-y-1/2" style={{ color: "var(--text-muted)" }} />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t.feed.searchPlaceholder}
              className="rh-input w-full pl-9 pr-3 py-2 text-sm"
            />
          </div>

          <div className="md:col-span-3">
            <select
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              className="rh-input w-full px-3 py-2 text-sm"
            >
              {DOMAINS.map((d) => (
                <option key={d} value={d}>
                  {t.domains[d as keyof typeof t.domains]}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2 flex items-center gap-2 text-xs">
            <span className="shrink-0" style={{ color: "var(--text-secondary)" }}>
              {t.feed.minScore}: <strong>{minScore}</strong>
            </span>
            <input
              type="range"
              min={0}
              max={90}
              step={5}
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="w-full accent-[var(--accent)]"
            />
          </div>

          <label className="md:col-span-2 flex items-center gap-2 text-xs cursor-pointer justify-end">
            <input
              type="checkbox"
              checked={hideBlocked}
              onChange={(e) => setHideBlocked(e.target.checked)}
              className="accent-[var(--accent)]"
            />
            <span style={{ color: "var(--text-secondary)" }}>{t.feed.hideBlocked}</span>
          </label>
        </div>
      </div>

      {/* Results Count */}
      <div className="text-xs font-medium" style={{ color: "var(--text-muted)" }}>
        {loading ? t.common.loading : t.feed.showingCount.replace("{count}", String(total))}
      </div>

      {/* Job Cards List */}
      {!loading && jobs.length === 0 ? (
        <div className="rh-card p-10 text-center space-y-3">
          <div className="text-lg font-bold">{t.feed.emptyTitle}</div>
          <p className="text-sm max-w-lg mx-auto" style={{ color: "var(--text-secondary)" }}>
            {t.feed.emptyHint}
          </p>
          <button
            onClick={handleSync}
            disabled={syncing}
            className="rh-btn-primary px-4 py-2 text-sm inline-flex items-center gap-2 cursor-pointer"
          >
            <RefreshCw className={`h-4 w-4 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? t.common.syncing : t.common.syncNow}
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {jobs.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              onStatusChange={handleStatusChange}
              onDismiss={handleDismiss}
              onDeepFit={handleDeepFit}
            />
          ))}
        </div>
      )}
    </div>
  );
};
