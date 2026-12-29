import React from "react";
import { useI18n } from "../i18n";
import type { ScoreBreakdown as ScoreBreakdownType } from "../types";

interface Props {
  score: ScoreBreakdownType;
}

export const ScoreBreakdown: React.FC<Props> = ({ score }) => {
  const { t } = useI18n();

  const bars = [
    { label: t.feed.wSemantic, value: score.semantic, color: "var(--accent)" },
    { label: t.feed.wSkills, value: score.skills, color: "var(--secondary)" },
    { label: t.feed.wSeniority, value: score.seniority, color: "var(--success)" },
    { label: t.feed.wFreshness, value: score.freshness, color: "var(--warning)" },
    { label: t.feed.wSalary, value: score.salary, color: "var(--accent)" },
  ];

  return (
    <div className="rh-card-elevated p-4 space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {bars.map((b) => (
          <div key={b.label} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span style={{ color: "var(--text-secondary)" }}>{b.label}</span>
              <span className="font-semibold">{Math.round(b.value)}</span>
            </div>
            <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: "var(--border-subtle)" }}>
              <div
                className="h-full rounded-full transition-all"
                style={{ width: `${Math.max(4, Math.min(100, b.value))}%`, backgroundColor: b.color }}
              />
            </div>
          </div>
        ))}
      </div>

      {score.negative_penalty > 0 && (
        <div
          className="text-xs px-3 py-2 rounded-lg font-medium"
          style={{ backgroundColor: "var(--danger-soft)", color: "var(--danger)" }}
        >
          {t.feed.wNegative}: -{score.negative_penalty} pts
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <div className="text-xs font-semibold mb-1.5" style={{ color: "var(--success)" }}>
            {t.feed.matchedSkills} ({score.matched_skills.length})
          </div>
          <div className="flex flex-wrap gap-1.5">
            {score.matched_skills.length > 0 ? (
              score.matched_skills.map((s) => (
                <span
                  key={s}
                  className="text-xs px-2 py-0.5 rounded-full font-medium"
                  style={{ backgroundColor: "var(--success-soft)", color: "var(--success)" }}
                >
                  {s}
                </span>
              ))
            ) : (
              <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                —
              </span>
            )}
          </div>
        </div>

        <div>
          <div className="text-xs font-semibold mb-1.5" style={{ color: "var(--danger)" }}>
            {t.feed.missingSkills} ({score.missing_skills.length})
          </div>
          <div className="flex flex-wrap gap-1.5">
            {score.missing_skills.length > 0 ? (
              score.missing_skills.map((s) => (
                <span
                  key={s}
                  className="text-xs px-2 py-0.5 rounded-full font-medium"
                  style={{ backgroundColor: "var(--danger-soft)", color: "var(--danger)" }}
                >
                  {s}
                </span>
              ))
            ) : (
              <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                —
              </span>
            )}
          </div>
        </div>
      </div>

      {score.nice_to_have_matched.length > 0 && (
        <div>
          <div className="text-xs font-semibold mb-1.5" style={{ color: "var(--secondary)" }}>
            {t.feed.niceMatched}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {score.nice_to_have_matched.map((s) => (
              <span
                key={s}
                className="text-xs px-2 py-0.5 rounded-full font-medium"
                style={{ backgroundColor: "var(--secondary-soft)", color: "var(--secondary)" }}
              >
                + {s}
              </span>
            ))}
          </div>
        </div>
      )}

      {score.notes.length > 0 && (
        <ul className="text-xs space-y-1 pt-1 border-t" style={{ borderColor: "var(--border-subtle)", color: "var(--text-secondary)" }}>
          {score.notes.map((n, i) => (
            <li key={i}>• {n}</li>
          ))}
        </ul>
      )}
    </div>
  );
};
