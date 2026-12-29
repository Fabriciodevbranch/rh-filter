import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../api/client";
import type { ThemeName } from "../types";

interface ThemeContextValue {
  theme: ThemeName;
  setTheme: (theme: ThemeName) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "dark",
  setTheme: () => {},
});

const STORAGE_KEY = "rh-filter-theme";

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setThemeState] = useState<ThemeName>(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === "dark" || saved === "lavender" || saved === "cozy") return saved;
    return "dark";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(STORAGE_KEY, theme);
  }, [theme]);

  useEffect(() => {
    api
      .getPreferences()
      .then((prefs) => {
        if (prefs.theme === "dark" || prefs.theme === "lavender" || prefs.theme === "cozy") {
          setThemeState(prefs.theme);
        }
      })
      .catch(() => {});
  }, []);

  const setTheme = (next: ThemeName) => {
    setThemeState(next);
    api.updatePreferences({ theme: next }).catch(() => {});
  };

  return <ThemeContext.Provider value={{ theme, setTheme }}>{children}</ThemeContext.Provider>;
};

export const useTheme = () => useContext(ThemeContext);
