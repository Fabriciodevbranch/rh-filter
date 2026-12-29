import React from "react";
import { RotateCcw, Save } from "lucide-react";
import { useI18n } from "../i18n";
import type { RankingWeights } from "../types";

export const DEFAULT_WEIGHTS: RankingWeights = {
  semantic: 0.35,
  skills: 0.30,
  seniority: 0.15,
  freshness: 0.10,
  salary: 0.10,
  negative_penalty: 0.25,
};

interface Props {
  weights: RankingWeights;
  onChange: (next: RankingWeights) => void;
  onSaveToProfile: () => void;
  saving?: boolean;
  canSave: boolean;
}

export const WeightSliders: React.FC<Props> = ({
  weights,
  onChange,
  onSaveToProfile,
  saving,
  canSave,
}) => {
  const { t } = useI18n();

  const items: Array<{ key: keyof RankingWeights; label: string }> = [
    { key: "semantic", label: t.feed.wSemantic },
    { key: "skills", label: t.feed.wSkills },
    { key: "seniority", label: t.feed.wSeniority },
    { key: "freshness", label: t.feed.wFreshness },
    { key: "salary", label: t.feed.wSalary },
    { key: "negative_penalty", label: t.feed.wNegative },
  ];

  return (
    <div className="rh-card p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{t.feed.weightsTitle}</h3>
        <div className="flex items-center gap-2">
          <button
            onClick={() => onChange(DEFAULT_WEIGHTS)}
            className="rh-btn-secondary px-2.5 py-1 text-xs flex items-center gap-1 cursor-pointer"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            {t.feed.weightsReset}
          </button>
          {canSave && (
            <button
              onClick={onSaveToProfile}
              disabled={saving}
              className="rh-btn-primary px-3 py-1 text-xs flex items-center gap-1 cursor-pointer"
            >
              <Save className="h-3.5 w-3.5" />
              {saving ? t.common.saving : t.feed.weightsSave}
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {items.map((item) => (
          <label key={item.key} className="block space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span style={{ color: "var(--text-secondary)" }}>{item.label}</span>
              <span className="font-semibold">{Math.round(weights[item.key] * 100)}%</span>
            </div>
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={Math.round(weights[item.key] * 100)}
              onChange={(e) =>
                onChange({ ...weights, [item.key]: Number(e.target.value) / 100 })
              }
              className="w-full accent-[var(--accent)] cursor-pointer"
            />
          </label>
        ))}
      </div>
    </div>
  );
};
