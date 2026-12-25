import { useQuery } from "@tanstack/react-query";
import { useMapScene } from "../lib/mapScene";
import { ErrorBox, Panel } from "../components/Panel";
import { SearchForm } from "../components/SearchForm";
import { api } from "../lib/api";
import { monthName, pct } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { riskColor } from "../lib/risk";

export function MapPage() {
  const { t, lang, country } = useI18n();
  const map = useQuery({ queryKey: ["map", country], queryFn: () => api.map(country), staleTime: Infinity });
  const routes = map.data?.routes.slice(0, 60) ?? [];
  useMapScene(
    {
      lines: routes.map((r) => ({ o: r.o, d: r.d, color: riskColor(r.late), opacity: 0.45, width: 1.2 })),
      labels: map.data?.airports.slice(0, 12).map((a) => a.code),
    },
    [map.data],
  );
  const big = map.data?.airports.slice(0, country === "us" ? 30 : 20) ?? [];
  const worst = big.reduce((a, b) => (b.late > a.late ? b : a), big[0]);
  const best = big.reduce((a, b) => (b.late < a.late ? b : a), big[0]);

  return (
    <Panel label={t("home.title")}>
      <div>
        <p className="text-sm font-bold text-accent">{t("home.kicker")}</p>
        <h1 className="masked mt-2 font-display text-[40px] leading-[1.02] font-bold tracking-tight md:text-[44px]">{t("home.title")}</h1>
        <p className="mt-3 text-base leading-relaxed text-soft">{t("home.lede")}</p>
      </div>
      {map.isError && <ErrorBox message={t("error.generic")} onRetry={() => map.refetch()} retryLabel={t("error.retry")} />}
      <SearchForm />
      {map.data && worst && best && (
        <div className="grid grid-cols-3 gap-2 border-t border-line pt-4">
          <div>
            <p className="font-mono text-xl font-bold">{pct(map.data.base_rate, lang, 1)}</p>
            <p className="mt-0.5 text-[13px] leading-snug text-soft">{t("home.lateShare", { month: monthName(map.data.month, lang) })}</p>
          </div>
          <div>
            <p className="font-mono text-xl font-bold text-high-ink">{worst.code}</p>
            <p className="mt-0.5 text-[13px] leading-snug text-soft">{t("home.worst", { v: pct(worst.late, lang, 1) })}</p>
          </div>
          <div>
            <p className="font-mono text-xl font-bold text-low-ink">{best.code}</p>
            <p className="mt-0.5 text-[13px] leading-snug text-soft">{t("home.best", { v: pct(best.late, lang, 1) })}</p>
          </div>
        </div>
      )}
    </Panel>
  );
}
