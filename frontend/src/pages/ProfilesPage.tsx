import React, { useEffect, useState } from "react";
import { Check, FileUp, Plus, ShieldAlert, Star, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import type { Profile, SkillItem } from "../types";

interface Props {
  profiles: Profile[];
  onRefresh: () => Promise<void>;
}

const DOMAINS = ["general", "engineering", "data", "product", "design", "marketing", "sales", "operations"];
const SENIORITIES = ["intern", "junior", "mid", "senior", "staff", "lead", "manager", "executive"];

export const ProfilesPage: React.FC<Props> = ({ profiles, onRefresh }) => {
  const { t } = useI18n();

  // PDF upload state
  const [file, setFile] = useState<File | null>(null);
  const [uploadName, setUploadName] = useState("");
  const [keepRawPdf, setKeepRawPdf] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");

  // Selected profile for editing
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState<Profile | null>(null);
  const [newSkill, setNewSkill] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    const active = profiles.find((p) => p.is_active) || profiles[0] || null;
    if (!selectedId && active) {
      setSelectedId(active.id);
    }
  }, [profiles, selectedId]);

  useEffect(() => {
    const found = profiles.find((p) => p.id === selectedId) || null;
    setDraft(found ? JSON.parse(JSON.stringify(found)) : null);
  }, [profiles, selectedId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setUploadError("");
    try {
      const created = await api.uploadPdf(file, uploadName.trim(), keepRawPdf, true);
      setFile(null);
      setUploadName("");
      setKeepRawPdf(false);
      await onRefresh();
      setSelectedId(created.id);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleCreateManual = async () => {
    const created = await api.createProfile({
      name: `Profile ${profiles.length + 1}`,
      headline: "International Remote Professional",
      domain: "general",
      seniority: "mid",
      is_active: true,
    });
    await onRefresh();
    setSelectedId(created.id);
  };

  const handleSaveDraft = async () => {
    if (!draft) return;
    setSaving(true);
    setSavedNotice(false);
    try {
      await api.updateProfile(draft.id, {
        name: draft.name,
        headline: draft.headline,
        summary: draft.summary,
        domain: draft.domain,
        seniority: draft.seniority,
        years_experience: draft.years_experience,
        skills: draft.skills,
        target_roles: draft.target_roles,
        languages: draft.languages,
        desired_salary_min: draft.desired_salary_min,
        desired_salary_currency: draft.desired_salary_currency,
        country: draft.country,
        timezone: draft.timezone,
        blocked_companies: draft.blocked_companies,
        blocked_keywords: draft.blocked_keywords,
        blocked_skills: draft.blocked_skills,
      });
      await onRefresh();
      setSavedNotice(true);
      setTimeout(() => setSavedNotice(false), 2500);
    } finally {
      setSaving(false);
    }
  };

  const addSkill = () => {
    if (!draft || !newSkill.trim()) return;
    const cleaned = newSkill.trim();
    if (draft.skills.some((s) => s.name.toLowerCase() === cleaned.toLowerCase())) {
      setNewSkill("");
      return;
    }
    const item: SkillItem = {
      name: cleaned,
      normalized: cleaned.toLowerCase(),
      category: draft.domain,
      must_have: false,
      proficiency: "intermediate",
    };
    setDraft({ ...draft, skills: [...draft.skills, item] });
    setNewSkill("");
  };

  const parseCsv = (val: string) =>
    val
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight">{t.profiles.title}</h1>
        <p className="text-sm mt-0.5" style={{ color: "var(--text-secondary)" }}>
          {t.profiles.subtitle}
        </p>
      </div>

      {/* Upload PDF Card */}
      <form onSubmit={handleUpload} className="rh-card p-5 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-bold flex items-center gap-2">
            <FileUp className="h-4 w-4" style={{ color: "var(--accent)" }} />
            {t.profiles.uploadTitle}
          </h2>
          <button
            type="button"
            onClick={handleCreateManual}
            className="rh-btn-secondary px-3 py-1.5 text-xs inline-flex items-center gap-1 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            {t.profiles.createManualBtn}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label
            className="flex flex-col items-center justify-center p-6 rounded-xl border-2 border-dashed cursor-pointer text-center transition"
            style={{
              borderColor: file ? "var(--accent)" : "var(--border-strong)",
              backgroundColor: "var(--bg-surface-elevated)",
            }}
          >
            <FileUp className="h-7 w-7 mb-2" style={{ color: "var(--accent)" }} />
            <span className="text-sm font-medium">
              {file ? file.name : t.profiles.uploadDrop}
            </span>
            <input
              type="file"
              accept=".pdf,application/pdf"
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </label>

          <div className="flex flex-col justify-between gap-3">
            <input
              type="text"
              value={uploadName}
              onChange={(e) => setUploadName(e.target.value)}
              placeholder={t.profiles.profileNamePlaceholder}
              className="rh-input w-full px-3 py-2 text-sm"
            />

            <label className="flex items-start gap-2 text-xs cursor-pointer" style={{ color: "var(--text-secondary)" }}>
              <input
                type="checkbox"
                checked={keepRawPdf}
                onChange={(e) => setKeepRawPdf(e.target.checked)}
                className="mt-0.5 accent-[var(--accent)]"
              />
              <span>{t.profiles.keepRawPdf}</span>
            </label>

            <button
              type="submit"
              disabled={!file || uploading}
              className="rh-btn-primary px-4 py-2.5 text-sm cursor-pointer"
            >
              {uploading ? t.profiles.uploading : t.profiles.uploadBtn}
            </button>
          </div>
        </div>

        {uploadError && (
          <div className="text-xs px-3 py-2 rounded-lg" style={{ backgroundColor: "var(--danger-soft)", color: "var(--danger)" }}>
            {uploadError}
          </div>
        )}
      </form>

      {/* Profiles Selector + Editor */}
      {profiles.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left: Profile List */}
          <div className="lg:col-span-4 space-y-3">
            <h3 className="text-sm font-bold">{t.profiles.yourProfiles}</h3>
            {profiles.map((p) => {
              const selected = p.id === selectedId;
              return (
                <div
                  key={p.id}
                  onClick={() => setSelectedId(p.id)}
                  className="rh-card p-4 space-y-2 cursor-pointer"
                  style={{
                    borderColor: selected ? "var(--accent)" : "var(--border-subtle)",
                    borderWidth: selected ? "2px" : "1px",
                  }}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="font-bold text-sm">{p.name}</div>
                      <div className="text-xs line-clamp-1" style={{ color: "var(--text-secondary)" }}>
                        {p.headline || p.domain}
                      </div>
                    </div>
                    {p.is_active && (
                      <span
                        className="text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0"
                        style={{ backgroundColor: "var(--success-soft)", color: "var(--success)" }}
                      >
                        {t.common.active}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center justify-between text-xs pt-1" style={{ color: "var(--text-muted)" }}>
                    <span>
                      {p.skills.length} skills • {p.seniority}
                    </span>
                    <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                      {!p.is_active && (
                        <button
                          onClick={async () => {
                            await api.activateProfile(p.id);
                            await onRefresh();
                          }}
                          className="rh-btn-secondary px-2 py-1 text-[11px] cursor-pointer"
                        >
                          {t.common.activate}
                        </button>
                      )}
                      <button
                        onClick={async () => {
                          await api.deleteProfile(p.id);
                          setSelectedId(null);
                          await onRefresh();
                        }}
                        className="p-1 rounded hover:opacity-80 cursor-pointer"
                        style={{ color: "var(--danger)" }}
                        title={t.common.delete}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Right: Detailed Editable Form */}
          {draft && (
            <div className="lg:col-span-8 rh-card p-5 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold">{t.profiles.editProfile}</h3>
                  {draft.embedding_model && (
                    <div className="text-xs" style={{ color: "var(--text-muted)" }}>
                      {t.profiles.modelBadge}: <code>{draft.embedding_model}</code>
                    </div>
                  )}
                </div>

                <button
                  onClick={handleSaveDraft}
                  disabled={saving}
                  className="rh-btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5 cursor-pointer"
                >
                  {savedNotice ? <Check className="h-3.5 w-3.5" /> : null}
                  {saving ? t.common.saving : savedNotice ? t.common.saved : t.common.save}
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <label className="space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>Name</span>
                  <input
                    className="rh-input w-full px-3 py-2 text-sm"
                    value={draft.name}
                    onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                  />
                </label>

                <label className="space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>{t.profiles.headline}</span>
                  <input
                    className="rh-input w-full px-3 py-2 text-sm"
                    value={draft.headline}
                    onChange={(e) => setDraft({ ...draft, headline: e.target.value })}
                  />
                </label>

                <label className="space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>{t.profiles.domain}</span>
                  <select
                    className="rh-input w-full px-3 py-2 text-sm"
                    value={draft.domain}
                    onChange={(e) => setDraft({ ...draft, domain: e.target.value })}
                  >
                    {DOMAINS.map((d) => (
                      <option key={d} value={d}>
                        {t.domains[d as keyof typeof t.domains]}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>{t.profiles.seniority}</span>
                  <select
                    className="rh-input w-full px-3 py-2 text-sm"
                    value={draft.seniority}
                    onChange={(e) => setDraft({ ...draft, seniority: e.target.value })}
                  >
                    {SENIORITIES.map((s) => (
                      <option key={s} value={s}>
                        {t.seniority[s as keyof typeof t.seniority]}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>{t.profiles.yearsExp}</span>
                  <input
                    type="number"
                    min={0}
                    max={40}
                    step={0.5}
                    className="rh-input w-full px-3 py-2 text-sm"
                    value={draft.years_experience ?? ""}
                    onChange={(e) =>
                      setDraft({ ...draft, years_experience: e.target.value ? Number(e.target.value) : null })
                    }
                  />
                </label>

                <div className="grid grid-cols-3 gap-2">
                  <label className="col-span-2 space-y-1 text-xs">
                    <span style={{ color: "var(--text-secondary)" }}>{t.profiles.desiredSalary}</span>
                    <input
                      type="number"
                      min={0}
                      step={5000}
                      placeholder="e.g. 70000"
                      className="rh-input w-full px-3 py-2 text-sm"
                      value={draft.desired_salary_min ?? ""}
                      onChange={(e) =>
                        setDraft({ ...draft, desired_salary_min: e.target.value ? Number(e.target.value) : null })
                      }
                    />
                  </label>
                  <label className="space-y-1 text-xs">
                    <span style={{ color: "var(--text-secondary)" }}>Currency</span>
                    <select
                      className="rh-input w-full px-2 py-2 text-sm"
                      value={draft.desired_salary_currency}
                      onChange={(e) => setDraft({ ...draft, desired_salary_currency: e.target.value })}
                    >
                      <option value="USD">USD</option>
                      <option value="EUR">EUR</option>
                    </select>
                  </label>
                </div>

                <label className="space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>{t.profiles.targetRoles}</span>
                  <input
                    className="rh-input w-full px-3 py-2 text-sm"
                    value={draft.target_roles.join(", ")}
                    onChange={(e) => setDraft({ ...draft, target_roles: parseCsv(e.target.value) })}
                  />
                </label>

                <label className="space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>{t.profiles.languages}</span>
                  <input
                    className="rh-input w-full px-3 py-2 text-sm"
                    value={draft.languages.join(", ")}
                    onChange={(e) => setDraft({ ...draft, languages: parseCsv(e.target.value) })}
                  />
                </label>
              </div>

              <label className="block space-y-1 text-xs">
                <span style={{ color: "var(--text-secondary)" }}>{t.profiles.summary}</span>
                <textarea
                  rows={3}
                  className="rh-input w-full px-3 py-2 text-sm"
                  value={draft.summary}
                  onChange={(e) => setDraft({ ...draft, summary: e.target.value })}
                />
              </label>

              {/* Editable Skills */}
              <div className="space-y-2">
                <div className="text-xs font-semibold" style={{ color: "var(--text-secondary)" }}>
                  {t.profiles.skills}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {draft.skills.map((sk, idx) => (
                    <span
                      key={`${sk.name}-${idx}`}
                      className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full font-medium border"
                      style={{
                        backgroundColor: sk.must_have ? "var(--accent-soft)" : "var(--bg-surface-elevated)",
                        borderColor: sk.must_have ? "var(--accent)" : "var(--border-subtle)",
                        color: sk.must_have ? "var(--accent)" : "var(--text-primary)",
                      }}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          const next = [...draft.skills];
                          next[idx] = { ...sk, must_have: !sk.must_have };
                          setDraft({ ...draft, skills: next });
                        }}
                        className="cursor-pointer"
                        title="Toggle Core / Must-Have"
                      >
                        <Star className={`h-3 w-3 ${sk.must_have ? "fill-current" : ""}`} />
                      </button>
                      <span>{sk.name}</span>
                      <button
                        type="button"
                        onClick={() => setDraft({ ...draft, skills: draft.skills.filter((_, i) => i !== idx) })}
                        className="cursor-pointer opacity-70 hover:opacity-100"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>

                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newSkill}
                    onChange={(e) => setNewSkill(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        addSkill();
                      }
                    }}
                    placeholder={t.profiles.addSkillPlaceholder}
                    className="rh-input flex-1 px-3 py-1.5 text-sm"
                  />
                  <button
                    type="button"
                    onClick={addSkill}
                    className="rh-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                  >
                    {t.common.add}
                  </button>
                </div>
              </div>

              {/* Negative Filters & Blocklists */}
              <div className="rh-card-elevated p-4 space-y-3">
                <div className="text-xs font-bold flex items-center gap-1.5" style={{ color: "var(--danger)" }}>
                  <ShieldAlert className="h-4 w-4" />
                  {t.profiles.blocklistsTitle}
                </div>

                <div className="grid grid-cols-1 gap-3">
                  <label className="space-y-1 text-xs">
                    <span style={{ color: "var(--text-secondary)" }}>{t.profiles.blockedCompanies}</span>
                    <input
                      className="rh-input w-full px-3 py-1.5 text-sm"
                      value={draft.blocked_companies.join(", ")}
                      onChange={(e) => setDraft({ ...draft, blocked_companies: parseCsv(e.target.value) })}
                    />
                  </label>
                  <label className="space-y-1 text-xs">
                    <span style={{ color: "var(--text-secondary)" }}>{t.profiles.blockedKeywords}</span>
                    <input
                      className="rh-input w-full px-3 py-1.5 text-sm"
                      value={draft.blocked_keywords.join(", ")}
                      onChange={(e) => setDraft({ ...draft, blocked_keywords: parseCsv(e.target.value) })}
                    />
                  </label>
                  <label className="space-y-1 text-xs">
                    <span style={{ color: "var(--text-secondary)" }}>{t.profiles.blockedSkills}</span>
                    <input
                      className="rh-input w-full px-3 py-1.5 text-sm"
                      value={draft.blocked_skills.join(", ")}
                      onChange={(e) => setDraft({ ...draft, blocked_skills: parseCsv(e.target.value) })}
                    />
                  </label>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
