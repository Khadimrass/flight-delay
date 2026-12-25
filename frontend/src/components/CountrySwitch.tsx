import { useQuery } from "@tanstack/react-query";
import { Link, useLocation } from "react-router-dom";
import { api } from "../lib/api";
import { samePage } from "../lib/country";
import { useI18n } from "../lib/i18n";

/** Choix du pays. Absent tant qu'un seul pays a un modèle en ligne. */
export function CountrySwitch({ className = "" }: { className?: string }) {
  const { t, country } = useI18n();
  const { pathname } = useLocation();
  const q = useQuery({ queryKey: ["countries"], queryFn: api.countries, staleTime: Infinity });
  const countries = q.data?.countries ?? [];
  if (countries.length < 2) return null;
  return (
    <nav aria-label={t("nav.country")} className={`rounded-full border border-line bg-paper p-1 ${className}`}>
      {countries.map((c) => (
        <Link
          key={c}
          to={samePage(pathname, c)}
          aria-current={c === country ? "true" : undefined}
          className={`inline-flex min-h-10 items-center rounded-full px-4 text-[13px] font-bold whitespace-nowrap no-underline transition-colors ${
            c === country ? "bg-card text-ink shadow-sm" : "text-soft hover:text-ink"
          }`}
        >
          {t(`country.${c}`)}
        </Link>
      ))}
    </nav>
  );
}
