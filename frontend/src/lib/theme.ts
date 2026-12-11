import { useCallback, useState } from "react";

const STORAGE = "ponctuel-theme";

/** Mode clair / sombre : classe `dark` sur <html>, choix gardé dans le navigateur. */
export function useTheme() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));
  const toggle = useCallback(() => {
    setDark((d) => {
      const next = !d;
      document.documentElement.classList.toggle("dark", next);
      try {
        localStorage.setItem(STORAGE, next ? "dark" : "light");
      } catch {
        /* stockage indisponible */
      }
      return next;
    });
  }, []);
  return { dark, toggle };
}
