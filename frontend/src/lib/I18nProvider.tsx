import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Lang } from "./api";
import type { Country } from "./country";
import { forgetLangInUrl, guessLang, I18nCtx, LANG_STORAGE, makeI18n, translate } from "./i18n";

function savedLang(): string | null {
  try {
    return localStorage.getItem(LANG_STORAGE);
  } catch {
    return null; // stockage indisponible
  }
}

export function I18nProvider({ children, initial, country = "us" }: { children: ReactNode; initial?: Lang; country?: Country }) {
  const [lang, setLangState] = useState<Lang>(() => initial ?? guessLang(window.location.search, savedLang(), navigator.language));
  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = translate(lang, "doc.title", undefined, country);
    document.querySelector('meta[name="description"]')?.setAttribute("content", translate(lang, "doc.description", undefined, country));
  }, [lang, country]);
  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    forgetLangInUrl();
    try {
      localStorage.setItem(LANG_STORAGE, l);
    } catch {
      /* stockage indisponible */
    }
  }, []);
  const value = useMemo(() => makeI18n(lang, setLang, country), [lang, setLang, country]);
  return <I18nCtx.Provider value={value}>{children}</I18nCtx.Provider>;
}
