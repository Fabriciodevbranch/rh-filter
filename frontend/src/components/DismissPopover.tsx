import React from "react";
import { X } from "lucide-react";
import { useI18n } from "../i18n";
import type { DismissReason } from "../types";

interface Props {
  onSelect: (reason: DismissReason) => void;
  onClose: () => void;
}

const REASONS: DismissReason[] = [
  "not_latam",
  "wrong_skills",
  "wrong_seniority",
  "hide_company",
  "low_comp",
  "other",
];

export const DismissPopover: React.FC<Props> = ({ onSelect, onClose }) => {
  const { t } = useI18n();

  return (
    <div
      className="rh-card p-3 w-64 shadow-xl border space-y-2 z-20"
      style={{ borderColor: "var(--border-strong)" }}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-xs font-semibold">{t.dismissReasons.title}</div>
          <div className="text-[11px]" style={{ color: "var(--text-muted)" }}>
            {t.dismissReasons.subtitle}
          </div>
        </div>
        <button onClick={onClose} className="p-0.5 cursor-pointer" style={{ color: "var(--text-muted)" }}>
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="flex flex-col gap-1">
        {REASONS.map((r) => (
          <button
            key={r}
            onClick={() => onSelect(r)}
            className="text-left text-xs px-2.5 py-1.5 rounded-lg transition cursor-pointer hover:opacity-90"
            style={{
              backgroundColor: "var(--bg-surface-elevated)",
              color: "var(--text-primary)",
            }}
          >
            {t.dismissReasons[r]}
          </button>
        ))}
      </div>
    </div>
  );
};
