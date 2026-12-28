import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { FactorList, HourCurve, RiskDonut } from "../components/Charts";
import { Icon } from "../components/Icon";
import { useMapScene } from "../lib/mapScene";
import { ErrorBox, Loading, Panel } from "../components/Panel";
import { SearchForm } from "../components/SearchForm";
import { searchToUrl, type SearchValues } from "../lib/search";
import { ApiError, api } from "../lib/api";
import { hourLabel, longDate, pct } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { oneIn, riskLevel } from "../lib/risk";

const LEVEL_STYLE = {
  low: "bg-low/15 text-low-ink",
  medium: "bg-mid/20 text-[#8a4b05] dark:text-mid",
  high: "bg-high/15 text-high-ink",
} as const;

export function PredictionPage() {
  const { t, lang, country } = useI18n();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [editing, setEditing] = useState(false);
  const search: SearchValues | null =
    params.get("from") && params.get("to") && params.get("date") && params.get("time") && params.get("carrier")
      ? { from: params.get("from")!, to: params.get("to")!, date: params.get("date")!, time: params.get("time")!, carrier: params.get("carrier")! }
      : null;

  const q = useQuery({
    queryKey: ["predict", country, search, lang],
    queryFn: () => api.predict({ origin: search!.from, dest: search!.to, date: search!.date, dep_time: search!.time, carrier: search!.carrier, lang, country }),
    enabled: search !== null,
    placeholderData: keepPreviousData,
    retry: false,
  });
  const p = q.data;
  useMapScene(
    search
      ? {
          lines: [{ o: search.from, d: search.to, color: "#c8326b", width: 4, opacity: 1 }],
          focus: search.to,
          dim: true,
          labels: [search.from, search.to],
          plane: { o: search.from, d: search.to },
          hideLegend: true,
        }
      : { lines: [] },
    [search?.from, search?.to],
  );

  if (!search || editing) {
    return (
      <Panel label={t("nav.predict")}>
        <h1 className="font-display text-[36px] leading-[1.05] font-bold">{t("home.title")}</h1>
        {!search && <p className="text-soft">{t("pred.missing")}</p>}
        <SearchForm key={JSON.stringify(search)} initial={search ?? undefined} />
      </Panel>
    );
  }

  const back = (
    <button type="button" onClick={() => setEditing(true)} className="inline-flex min-h-9 items-center gap-2 self-start text-sm font-bold text-accent">
      <Icon name="back" size={16} /> {t("pred.back")}
    </button>
  );

  if (q.isPending) {
    return (
      <Panel label={t("pred.loading")}>
        {back}
        <h1 className="vol font-display text-[40px] leading-[1.05] font-bold">
          {search.from} → {search.to}
        </h1>
        <Loading text={t("pred.loading")} />
      </Panel>
    );
  }
  if (q.isError || !p) {
    const msg = q.error instanceof ApiError && q.error.status === 422 ? q.error.message || t("pred.invalid") : t("error.generic");
    return (
      <Panel label={t("nav.predict")}>
        {back}
        <ErrorBox message={msg} onRetry={() => q.refetch()} retryLabel={t("error.retry")} />
      </Panel>
    );
  }

  const level = riskLevel(p.risk, p.base_rate);
  const hour = Number(search.time.slice(0, 2));
  const best = p.by_hour.reduce((a, b) => (b.risk < a.risk ? b : a), p.by_hour[0]);
  const pickHour = (h: number) => navigate(searchToUrl(country, { ...search, time: `${String(h).padStart(2, "0")}:00` }), { replace: true });
  const [before, after] = t("pred.ratio", { strong: "\u0000", base: pct(p.base_rate, lang, 1) }).split("\u0000");

  const hoursCard = (
    <section aria-label={t("pred.hours")} className="rounded-[20px] bg-card p-6 shadow-[0_20px_40px_-26px_rgba(20,32,51,0.45)] md:fixed md:right-6 md:bottom-6 md:z-10 md:w-[400px]">
      <h2 className="mb-2 text-base font-bold">{t("pred.hours")}</h2>
      <HourCurve hours={p.by_hour} current={hour} base={p.base_rate} lang={lang} onPick={pickHour} />
      <p className="mt-2 text-sm leading-snug">
        {best && best.hour !== hour && best.risk < p.risk - 0.01 ? (
          <>
            {t("pred.best", { h: hourLabel(best.hour, lang), v: "\u0000" }).split("\u0000")[0]}
            <strong className="text-low-ink">{pct(best.risk, lang, 1)}</strong>
            {t("pred.best", { h: hourLabel(best.hour, lang), v: "\u0000" }).split("\u0000")[1]}
          </>
        ) : (
          t("pred.bestIsNow")
        )}
      </p>
      <p className="mt-1 text-[13px] text-soft">{t("pred.pickHour")}</p>
    </section>
  );

  return (
    <div className="flex w-full flex-col gap-4 md:contents">
      <Panel label={`${p.flight.origin} → ${p.flight.dest}`}>
        {back}
        <div>
          <h1 className="vol font-display text-[40px] leading-[1.05] font-bold">
            {p.flight.origin} → {p.flight.dest}
          </h1>
          <p className="mt-1 text-[15px] text-soft">
            {t("pred.subtitle", { carrier: p.flight.carrier_name, date: longDate(p.flight.date, lang), dep: p.flight.dep, arr: p.flight.arr })}
          </p>
        </div>
        <div className={`flex items-center gap-6 rounded-2xl bg-paper p-4 transition-opacity ${q.isPlaceholderData ? "opacity-60" : ""}`} aria-live="polite">
          <RiskDonut risk={p.risk} base={p.base_rate} />
          <div>
            <p className={`inline-block rounded-full px-3 py-1 text-[13px] font-bold ${LEVEL_STYLE[level]}`}>{t(`level.${level}`)}</p>
            <p className="mt-2 text-[15px] leading-snug">
              {before}
              <strong>{t("pred.ratioStrong", { n: oneIn(p.risk) })}</strong>
              {after}
            </p>
          </div>
        </div>
        {p.carrier_on_route === 0 && <p className="text-sm text-soft">{t("pred.notOperated", { carrier: p.flight.carrier_name })}</p>}
        <div>
          <h2 className="mb-1 text-base font-bold">{t("pred.why")}</h2>
          <FactorList factors={p.factors} />
        </div>
        <div className="md:hidden">{hoursCard}</div>
        <p className="flex gap-2 text-[13px] leading-snug text-soft">
          <Icon name="info" size={18} className="flex-none" />
          <span>{t("pred.note")}</span>
        </p>
      </Panel>
      <div className="hidden md:block">{hoursCard}</div>
    </div>
  );
}
