import React from "react";
import {
  Briefcase,
  Coffee,
  FileText,
  Globe,
  Kanban,
  Moon,
  Settings,
  Sparkles,
} from "lucide-react";
import { useI18n } from "../i18n";
import { useTheme } from "../theme/ThemeContext";
import type { Profile, ThemeName } from "../types";

export type NavTab = "feed" | "profiles" | "tracker" | "settings";

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  activeProfile: Profile | null;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({
  activeTab,
  onSelectTab,
  activeProfile,
  children,
}) => {
  const { t, locale, setLocale } = useI18n();
  const { theme, setTheme } = useTheme();

  const navItems: Array<{ id: NavTab; label: string; icon: React.ReactNode }> = [
    { id: "feed", label: t.nav.feed, icon: <Briefcase className="h-4 w-4" /> },
    { id: "profiles", label: t.nav.profiles, icon: <FileText className="h-4 w-4" /> },
    { id: "tracker", label: t.nav.tracker, icon: <Kanban className="h-4 w-4" /> },
    { id: "settings", label: t.nav.settings, icon: <Settings className="h-4 w-4" /> },
  ];

  const themeOptions: Array<{ id: ThemeName; label: string; icon: React.ReactNode; dot: string }> = [
    { id: "dark", label: t.themes.dark, icon: <Moon className="h-3.5 w-3.5" />, dot: "#818cf8" },
    { id: "lavender", label: t.themes.lavender, icon: <Sparkles className="h-3.5 w-3.5" />, dot: "#d946ef" },
    { id: "cozy", label: t.themes.cozy, icon: <Coffee className="h-3.5 w-3.5" />, dot: "#c45d3a" },
  ];

  return (
    <div className="min-h-screen flex flex-col">
      <header
        className="sticky top-0 z-30 backdrop-blur-md border-b"
        style={{
          backgroundColor: "color-mix(in srgb, var(--bg-surface) 88%, transparent)",
          borderColor: "var(--border-subtle)",
        }}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          {/* Brand */}
          <div className="flex items-center gap-3">
            <div
              className="h-9 w-9 rounded-xl flex items-center justify-center font-bold text-sm shadow-sm"
              style={{
                background:
                  theme === "lavender"
                    ? "linear-gradient(135deg, #a855f7, #ec4899)"
                    : theme === "cozy"
                      ? "linear-gradient(135deg, #c45d3a, #4f7a5a)"
                      : "linear-gradient(135deg, #6366f1, #38bdf8)",
                color: "#ffffff",
              }}
            >
              RH
            </div>
            <div>
              <div className="font-bold tracking-tight text-base leading-tight">rh-filter</div>
              <div className="text-xs" style={{ color: "var(--text-muted)" }}>
                {t.appTagline}
              </div>
            </div>
          </div>

          {/* Primary Navigation */}
          <nav className="flex items-center gap-1 p-1 rounded-xl border" style={{ backgroundColor: "var(--bg-surface-elevated)", borderColor: "var(--border-subtle)" }}>
            {navItems.map((item) => {
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onSelectTab(item.id)}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium transition cursor-pointer"
                  style={{
                    backgroundColor: active ? "var(--accent)" : "transparent",
                    color: active ? "var(--accent-fg)" : "var(--text-secondary)",
                  }}
                >
                  {item.icon}
                  <span className="hidden sm:inline">{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Controls: Active Profile + 3-Theme Switcher + EN/PT-BR */}
          <div className="flex items-center gap-2 flex-wrap">
            <button
              onClick={() => onSelectTab("profiles")}
              className="hidden md:flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs border cursor-pointer"
              style={{
                backgroundColor: activeProfile ? "var(--accent-soft)" : "var(--warning-soft)",
                borderColor: "var(--border-subtle)",
                color: activeProfile ? "var(--accent)" : "var(--warning)",
              }}
              title={activeProfile ? activeProfile.headline : t.common.uploadFirst}
            >
              <FileText className="h-3.5 w-3.5" />
              <span className="max-w-[140px] truncate font-medium">
                {activeProfile ? activeProfile.name : t.common.noProfile}
              </span>
            </button>

            {/* 3-Theme Switcher */}
            <div
              className="flex items-center gap-0.5 p-1 rounded-xl border"
              style={{ backgroundColor: "var(--bg-surface-elevated)", borderColor: "var(--border-subtle)" }}
              role="group"
              aria-label="Theme switcher"
            >
              {themeOptions.map((opt) => {
                const selected = theme === opt.id;
                return (
                  <button
                    key={opt.id}
                    onClick={() => setTheme(opt.id)}
                    className="flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-medium transition cursor-pointer"
                    style={{
                      backgroundColor: selected ? "var(--bg-surface)" : "transparent",
                      color: selected ? "var(--text-primary)" : "var(--text-muted)",
                      boxShadow: selected ? "0 1px 4px rgba(0,0,0,0.12)" : "none",
                    }}
                    title={opt.label}
                  >
                    <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: opt.dot }} />
                    {opt.icon}
                    <span className="hidden lg:inline">{opt.label}</span>
                  </button>
                );
              })}
            </div>

            {/* EN / PT-BR Switcher */}
            <button
              onClick={() => setLocale(locale === "en" ? "pt" : "en")}
              className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold border cursor-pointer"
              style={{
                backgroundColor: "var(--bg-surface-elevated)",
                borderColor: "var(--border-subtle)",
                color: "var(--text-primary)",
              }}
              title="Switch language / Trocar idioma"
            >
              <Globe className="h-3.5 w-3.5" style={{ color: "var(--accent)" }} />
              <span>{locale === "pt" ? "PT-BR" : "EN"}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">{children}</main>
    </div>
  );
};
