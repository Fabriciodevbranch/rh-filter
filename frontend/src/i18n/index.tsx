import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../api/client";
import type { Locale } from "../types";
import { en, type TranslationDict } from "./en";
import { pt } from "./pt";

interface I18nContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: TranslationDict;
}

const I18nContext = createContext<I18nContextValue>({
  locale: "en",
  setLocale: () => {},
  t: en,
});

const STORAGE_KEY = "rh-filter-locale";

export const I18nProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [locale, setLocaleState] = useState<Locale>(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    return saved === "pt" ? "pt" : "en";
  });

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, locale);
    document.documentElement.lang = locale === "pt" ? "pt-BR" : "en";
  }, [locale]);

  useEffect(() => {
    api
      .getPreferences()
      .then((prefs) => {
        if (prefs.locale === "en" || prefs.locale === "pt") {
          setLocaleState(prefs.locale);
        }
      })
      .catch(() => {});
  }, []);

  const setLocale = (next: Locale) => {
    setLocaleState(next);
    api.updatePreferences({ locale: next }).catch(() => {});
  };

  return (
    <I18nContext.Provider value={{ locale, setLocale, t: locale === "pt" ? pt : en }}>
      {children}
    </I18nContext.Provider>
  );
};

export const useI18n = () => useContext(I18nContext);
