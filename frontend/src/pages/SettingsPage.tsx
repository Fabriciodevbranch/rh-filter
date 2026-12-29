import React, { useCallback, useEffect, useState } from "react";
import {
  Building2,
  CheckCircle2,
  Cpu,
  KeyRound,
  Plus,
  RefreshCw,
  Rss,
  Sparkles,
  Trash2,
} from "lucide-react";
import { api } from "../api/client";
import { useI18n } from "../i18n";
import type { AtsBoard, HealthInfo, LlmConfig, SourceConfig, SyncLog } from "../types";

export const SettingsPage: React.FC = () => {
  const { t } = useI18n();

  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [sources, setSources] = useState<SourceConfig[]>([]);
  const [boards, setBoards] = useState<AtsBoard[]>([]);
  const [logs, setLogs] = useState<SyncLog[]>([]);
  const [llm, setLlm] = useState<LlmConfig>({
    provider: "",
    model_name: "",
    base_url: "",
    enabled: false,
    has_api_key: false,
    masked_api_key: "",
  });

  // Paid aggregator form buffers
  const [credDrafts, setCredDrafts] = useState<Record<string, Record<string, string>>>({});
  const [queryDrafts, setQueryDrafts] = useState<Record<string, string>>({});

  // New ATS board form
  const [newBoardProvider, setNewBoardProvider] = useState<"greenhouse" | "lever" | "ashby">("greenhouse");
  const [newBoardCompany, setNewBoardCompany] = useState("");
  const [newBoardSlug, setNewBoardSlug] = useState("");
  const [boardError, setBoardError] = useState("");

  // LLM form
  const [llmKeyInput, setLlmKeyInput] = useState("");
  const [llmTestResult, setLlmTestResult] = useState<{ ok: boolean; message: string } | null>(null);
  const [llmTesting, setLlmTesting] = useState(false);

  const [syncing, setSyncing] = useState(false);
  const [toast, setToast] = useState("");

  const flash = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(""), 3000);
  };

  const loadAll = useCallback(async () => {
    const [h, s, b, l, sl] = await Promise.all([
      api.health().catch(() => null),
      api.listSources(),
      api.listAtsBoards(),
      api.getLlmConfig(),
      api.listSyncLogs(),
    ]);
    setHealth(h);
    setSources(s);
    setBoards(b);
    setLlm(l);
    setLogs(sl);

    const qMap: Record<string, string> = {};
    s.forEach((src) => {
      qMap[src.source_key] = (src.search_queries || []).join("\n");
    });
    setQueryDrafts(qMap);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const freeSources = sources.filter((s) => s.source_type === "free" || s.source_type === "ats");
  const paidSources = sources.filter((s) => s.source_type === "paid");

  const handleToggleSource = async (src: SourceConfig) => {
    await api.updateSource(src.source_key, { enabled: !src.enabled });
    await loadAll();
  };

  const handleSavePaidSource = async (src: SourceConfig) => {
    const creds = credDrafts[src.source_key] || {};
    const queries = (queryDrafts[src.source_key] || "")
      .split("\n")
      .map((x) => x.trim())
      .filter(Boolean);
    await api.updateSource(src.source_key, {
      credentials: Object.keys(creds).length ? creds : undefined,
      search_queries: queries,
    });
    setCredDrafts((prev) => ({ ...prev, [src.source_key]: {} }));
    await loadAll();
    flash(`${src.display_name} saved`);
  };

  const handleClearPaidSource = async (src: SourceConfig) => {
    const clears: Record<string, string> = {};
    src.credential_fields.forEach((f) => {
      clears[f] = "__CLEAR__";
    });
    await api.updateSource(src.source_key, { enabled: false, credentials: clears });
    await loadAll();
    flash(`${src.display_name} credentials cleared`);
  };

  const handleAddBoard = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newBoardCompany.trim() || !newBoardSlug.trim()) return;
    setBoardError("");
    try {
      await api.addAtsBoard({
        provider: newBoardProvider,
        company_name: newBoardCompany.trim(),
        slug: newBoardSlug.trim(),
      });
      setNewBoardCompany("");
      setNewBoardSlug("");
      await loadAll();
    } catch (err) {
      setBoardError(err instanceof Error ? err.message : "Failed to add board");
    }
  };

  const handleSaveLlm = async (e: React.FormEvent) => {
    e.preventDefault();
    const updated = await api.updateLlmConfig({
      provider: llm.provider,
      model_name: llm.model_name,
      base_url: llm.base_url,
      api_key: llmKeyInput.trim() ? llmKeyInput.trim() : undefined,
      enabled: llm.provider !== "" && llm.enabled,
    });
    setLlm(updated);
    setLlmKeyInput("");
    flash("LLM settings saved");
  };

  const handleTestLlm = async () => {
    setLlmTesting(true);
    setLlmTestResult(null);
    try {
      const res = await api.testLlm();
      setLlmTestResult(res);
    } finally {
      setLlmTesting(false);
    }
  };

  const handleSyncNow = async () => {
    setSyncing(true);
    try {
      await api.triggerSync();
      await loadAll();
      flash("Sync finished");
    } finally {
      setSyncing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">{t.settings.title}</h1>
          <p className="text-sm mt-0.5" style={{ color: "var(--text-secondary)" }}>
            {t.settings.subtitle}
          </p>
        </div>

        <button
          onClick={handleSyncNow}
          disabled={syncing}
          className="rh-btn-primary px-4 py-2 text-xs inline-flex items-center gap-1.5 self-start cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
          {syncing ? t.common.syncing : t.common.syncNow}
        </button>
      </div>

      {toast && (
        <div
          className="text-xs px-3.5 py-2 rounded-lg font-medium inline-flex items-center gap-1.5"
          style={{ backgroundColor: "var(--success-soft)", color: "var(--success)" }}
        >
          <CheckCircle2 className="h-4 w-4" />
          {toast}
        </div>
      )}

      {/* System / ONNX Status Strip */}
      {health && (
        <div className="rh-card p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4" style={{ color: "var(--accent)" }} />
            <span style={{ color: "var(--text-secondary)" }}>{t.settings.embeddingStatus}:</span>
            <code className="px-2 py-0.5 rounded" style={{ backgroundColor: "var(--bg-surface-elevated)" }}>
              {health.embedding_backend}
            </code>
          </div>
          <div style={{ color: "var(--text-muted)" }}>
            Auto-sync: every {health.sync_interval_hours}h ({health.scheduler_running ? "active" : "paused"})
          </div>
        </div>
      )}

      {/* 1. Free Built-in Sources */}
      <section className="rh-card p-5 space-y-4">
        <div>
          <h2 className="text-base font-bold flex items-center gap-2">
            <Rss className="h-4 w-4" style={{ color: "var(--success)" }} />
            {t.settings.freeSourcesTitle}
          </h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-secondary)" }}>
            {t.settings.freeSourcesDesc}
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {freeSources.map((src) => (
            <div key={src.source_key} className="rh-card-elevated p-3.5 flex items-start justify-between gap-3">
              <div className="space-y-1 min-w-0">
                <div className="font-semibold text-sm">{src.display_name}</div>
                <div className="text-xs" style={{ color: "var(--text-secondary)" }}>
                  {src.description}
                </div>
                <div className="text-[11px]" style={{ color: "var(--text-muted)" }}>
                  Status: <strong>{src.last_status}</strong>
                  {src.last_fetched_count > 0 ? ` • ${src.last_fetched_count} jobs` : ""}
                  {src.last_error ? ` • ${src.last_error}` : ""}
                </div>
              </div>
              <input
                type="checkbox"
                checked={src.enabled}
                onChange={() => handleToggleSource(src)}
                className="h-4 w-4 mt-1 accent-[var(--accent)] cursor-pointer shrink-0"
              />
            </div>
          ))}
        </div>
      </section>

      {/* 2. Paid / Freemium Aggregators */}
      <section className="rh-card p-5 space-y-4">
        <div>
          <h2 className="text-base font-bold flex items-center gap-2">
            <KeyRound className="h-4 w-4" style={{ color: "var(--accent)" }} />
            {t.settings.paidSourcesTitle}
          </h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-secondary)" }}>
            {t.settings.paidSourcesDesc}
          </p>
        </div>

        <div className="space-y-4">
          {paidSources.map((src) => (
            <div key={src.source_key} className="rh-card-elevated p-4 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-bold text-sm">{src.display_name}</span>
                    <span
                      className="text-[11px] font-semibold px-2 py-0.5 rounded-full"
                      style={{
                        backgroundColor: src.has_credentials ? "var(--success-soft)" : "var(--bg-surface)",
                        color: src.has_credentials ? "var(--success)" : "var(--text-muted)",
                      }}
                    >
                      {src.has_credentials ? "Key Configured" : "Dormant (No Key)"}
                    </span>
                  </div>
                  <p className="text-xs mt-0.5" style={{ color: "var(--text-secondary)" }}>
                    {src.description}
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={src.enabled}
                  onChange={() => handleToggleSource(src)}
                  className="h-4 w-4 mt-1 accent-[var(--accent)] cursor-pointer"
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="space-y-2">
                  {src.credential_fields.map((field) => (
                    <label key={field} className="block space-y-1 text-xs">
                      <span className="uppercase tracking-wide" style={{ color: "var(--text-secondary)" }}>
                        {field}
                        {src.masked_credentials[field] ? ` (saved: ${src.masked_credentials[field]})` : ""}
                      </span>
                      <input
                        type="password"
                        value={credDrafts[src.source_key]?.[field] || ""}
                        onChange={(e) =>
                          setCredDrafts((prev) => ({
                            ...prev,
                            [src.source_key]: { ...(prev[src.source_key] || {}), [field]: e.target.value },
                          }))
                        }
                        placeholder={src.masked_credentials[field] ? "Leave blank to keep existing" : `Enter ${field}`}
                        className="rh-input w-full px-3 py-1.5 text-sm"
                      />
                    </label>
                  ))}
                </div>

                <label className="block space-y-1 text-xs">
                  <span style={{ color: "var(--text-secondary)" }}>{t.settings.searchQueriesLabel}</span>
                  <textarea
                    rows={3}
                    value={queryDrafts[src.source_key] || ""}
                    onChange={(e) => setQueryDrafts((prev) => ({ ...prev, [src.source_key]: e.target.value }))}
                    className="rh-input w-full px-3 py-1.5 text-xs"
                  />
                </label>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleSavePaidSource(src)}
                  className="rh-btn-primary px-3.5 py-1.5 text-xs cursor-pointer"
                >
                  {t.settings.saveKey}
                </button>
                {src.has_credentials && (
                  <button
                    onClick={() => handleClearPaidSource(src)}
                    className="rh-btn-secondary px-3 py-1.5 text-xs cursor-pointer"
                    style={{ color: "var(--danger)" }}
                  >
                    {t.settings.clearKey}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 3. Optional Pluggable LLM (Smart Budget Mode) */}
      <form onSubmit={handleSaveLlm} className="rh-card p-5 space-y-4">
        <div>
          <h2 className="text-base font-bold flex items-center gap-2">
            <Sparkles className="h-4 w-4" style={{ color: "var(--accent)" }} />
            {t.settings.llmTitle}
          </h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-secondary)" }}>
            {t.settings.llmDesc}
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="space-y-1 text-xs">
            <span style={{ color: "var(--text-secondary)" }}>{t.settings.llmProvider}</span>
            <select
              className="rh-input w-full px-3 py-2 text-sm"
              value={llm.provider}
              onChange={(e) => {
                const p = e.target.value as LlmConfig["provider"];
                setLlm({
                  ...llm,
                  provider: p,
                  enabled: p !== "",
                  model_name:
                    p === "gemini"
                      ? "gemini-2.5-flash"
                      : p === "openai"
                        ? "gpt-4o-mini"
                        : p === "ollama"
                          ? "llama3.2:3b"
                          : "",
                  base_url: p === "ollama" ? llm.base_url || "http://host.docker.internal:11434" : "",
                });
              }}
            >
              <option value="">{t.settings.llmDisabled}</option>
              <option value="gemini">Google Gemini (Flash)</option>
              <option value="openai">OpenAI (or compatible API)</option>
              <option value="ollama">Ollama (Local)</option>
            </select>
          </label>

          <label className="space-y-1 text-xs">
            <span style={{ color: "var(--text-secondary)" }}>{t.settings.llmModel}</span>
            <input
              className="rh-input w-full px-3 py-2 text-sm"
              value={llm.model_name}
              onChange={(e) => setLlm({ ...llm, model_name: e.target.value })}
              placeholder="gemini-2.5-flash / gpt-4o-mini / llama3.2:3b"
            />
          </label>

          {llm.provider !== "" && llm.provider !== "ollama" && (
            <label className="space-y-1 text-xs">
              <span style={{ color: "var(--text-secondary)" }}>
                {t.settings.llmApiKey} {llm.masked_api_key ? `(saved: ${llm.masked_api_key})` : ""}
              </span>
              <input
                type="password"
                className="rh-input w-full px-3 py-2 text-sm"
                value={llmKeyInput}
                onChange={(e) => setLlmKeyInput(e.target.value)}
                placeholder={llm.has_api_key ? "Leave blank to keep existing key" : "Enter API key"}
              />
            </label>
          )}

          {(llm.provider === "ollama" || llm.provider === "openai") && (
            <label className="space-y-1 text-xs">
              <span style={{ color: "var(--text-secondary)" }}>{t.settings.llmBaseUrl}</span>
              <input
                className="rh-input w-full px-3 py-2 text-sm"
                value={llm.base_url}
                onChange={(e) => setLlm({ ...llm, base_url: e.target.value })}
                placeholder="http://host.docker.internal:11434"
              />
            </label>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button type="submit" className="rh-btn-primary px-4 py-2 text-xs cursor-pointer">
            {t.settings.llmSave}
          </button>
          {llm.provider !== "" && (
            <button
              type="button"
              onClick={handleTestLlm}
              disabled={llmTesting}
              className="rh-btn-secondary px-3.5 py-2 text-xs cursor-pointer"
            >
              {llmTesting ? t.common.loading : t.settings.llmTest}
            </button>
          )}
        </div>

        {llmTestResult && (
          <div
            className="text-xs px-3 py-2 rounded-lg font-medium"
            style={{
              backgroundColor: llmTestResult.ok ? "var(--success-soft)" : "var(--danger-soft)",
              color: llmTestResult.ok ? "var(--success)" : "var(--danger)",
            }}
          >
            {llmTestResult.message}
          </div>
        )}
      </form>

      {/* 4. Curated & Custom ATS Company Boards */}
      <section className="rh-card p-5 space-y-4">
        <div>
          <h2 className="text-base font-bold flex items-center gap-2">
            <Building2 className="h-4 w-4" style={{ color: "var(--secondary)" }} />
            {t.settings.atsTitle}
          </h2>
          <p className="text-xs mt-0.5" style={{ color: "var(--text-secondary)" }}>
            {t.settings.atsDesc}
          </p>
        </div>

        <form onSubmit={handleAddBoard} className="grid grid-cols-1 sm:grid-cols-12 gap-2">
          <select
            value={newBoardProvider}
            onChange={(e) => setNewBoardProvider(e.target.value as "greenhouse" | "lever" | "ashby")}
            className="rh-input sm:col-span-3 px-3 py-2 text-xs"
          >
            <option value="greenhouse">Greenhouse</option>
            <option value="lever">Lever</option>
            <option value="ashby">Ashby</option>
          </select>
          <input
            type="text"
            value={newBoardCompany}
            onChange={(e) => setNewBoardCompany(e.target.value)}
            placeholder={t.settings.companyName}
            className="rh-input sm:col-span-4 px-3 py-2 text-xs"
          />
          <input
            type="text"
            value={newBoardSlug}
            onChange={(e) => setNewBoardSlug(e.target.value)}
            placeholder={t.settings.boardSlug}
            className="rh-input sm:col-span-3 px-3 py-2 text-xs"
          />
          <button
            type="submit"
            className="rh-btn-primary sm:col-span-2 px-3 py-2 text-xs inline-flex items-center justify-center gap-1 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            {t.common.add}
          </button>
        </form>

        {boardError && (
          <div className="text-xs" style={{ color: "var(--danger)" }}>
            {boardError}
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 max-h-80 overflow-y-auto pr-1">
          {boards.map((b) => (
            <div key={b.id} className="rh-card-elevated px-3 py-2.5 flex items-center justify-between gap-2 text-xs">
              <div className="min-w-0">
                <div className="font-semibold truncate">{b.company_name}</div>
                <div className="text-[11px] truncate" style={{ color: "var(--text-muted)" }}>
                  {b.provider}:{b.slug}
                  {b.last_job_count > 0 ? ` • ${b.last_job_count} remote` : ""}
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <input
                  type="checkbox"
                  checked={b.enabled}
                  onChange={async () => {
                    await api.updateAtsBoard(b.id, { enabled: !b.enabled });
                    await loadAll();
                  }}
                  className="accent-[var(--accent)] cursor-pointer"
                />
                <button
                  onClick={async () => {
                    await api.deleteAtsBoard(b.id);
                    await loadAll();
                  }}
                  className="p-1 cursor-pointer opacity-70 hover:opacity-100"
                  style={{ color: "var(--danger)" }}
                  title={t.common.delete}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 5. Recent Sync Logs */}
      <section className="rh-card p-5 space-y-3">
        <h2 className="text-base font-bold">{t.settings.syncHistoryTitle}</h2>
        {logs.length === 0 ? (
          <div className="text-xs" style={{ color: "var(--text-muted)" }}>
            {t.settings.neverSynced}
          </div>
        ) : (
          <div className="space-y-2">
            {logs.slice(0, 6).map((log) => (
              <div
                key={log.id}
                className="rh-card-elevated px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs"
              >
                <div>
                  <span className="font-semibold uppercase mr-2">{log.status}</span>
                  <span style={{ color: "var(--text-secondary)" }}>
                    {new Date(log.started_at).toLocaleString()} ({log.trigger})
                  </span>
                </div>
                <div style={{ color: "var(--text-secondary)" }}>
                  Fetched: <strong>{log.jobs_fetched}</strong> • New: <strong>{log.jobs_new}</strong> • Updated:{" "}
                  <strong>{log.jobs_updated}</strong>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
