import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Lang } from "./api";
import type { Country } from "./country";
import { I18nCtx, LANG_STORAGE, makeI18n } from "./i18n";

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(LANG_STORAGE);
    if (saved === "fr" || saved === "en") return saved;
  } catch {
    /* stockage indisponible */
  }
  return typeof navigator !== "undefined" && navigator.language?.startsWith("fr") ? "fr" : "en";
}

export function I18nProvider({ children, initial, country = "us" }: { children: ReactNode; initial?: Lang; country?: Country }) {
  const [lang, setLangState] = useState<Lang>(() => initial ?? initialLang());
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try {
      localStorage.setItem(LANG_STORAGE, l);
    } catch {
      /* stockage indisponible */
    }
  }, []);
  const value = useMemo(() => makeI18n(lang, setLang, country), [lang, setLang, country]);
  return <I18nCtx.Provider value={value}>{children}</I18nCtx.Provider>;
}
