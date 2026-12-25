import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { HourBars } from "../components/Charts";
import { Icon } from "../components/Icon";
import { MorphLink } from "../components/MorphLink";
import { useMapScene } from "../lib/mapScene";
import { ErrorBox, Loading, Panel } from "../components/Panel";
import { defaultSearch, searchToUrl } from "../lib/search";
import { ApiError, api } from "../lib/api";
import { inCountry } from "../lib/country";
import { hourLabel, monthName, num, pct } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { riskColor } from "../lib/risk";

export function AirportPage() {
  const { code = "" } = useParams();
  const { t, lang, country } = useI18n();
  const q = useQuery({ queryKey: ["airport", country, code.toUpperCase()], queryFn: () => api.airport(country, code), retry: false });
  const a = q.data;
  useMapScene(
    {
      lines: (a?.destinations ?? []).map((d) => ({ o: a!.code, d: d.code, color: riskColor(d.late), width: 2.6, opacity: 0.9 })),
      focus: code.toUpperCase(),
      dim: true,
      labels: a ? [a.code, ...a.destinations.map((d) => d.code)] : [code.toUpperCase()],
    },
    [a, code],
  );

  const back = (
    <Link to={inCountry(country, "/")} className="inline-flex min-h-9 items-center gap-2 self-start text-sm font-bold text-accent no-underline">
      <Icon name="back" size={16} /> {t("airport.back")}
    </Link>
  );

  if (q.isPending) return <Panel label={code}>{back}<Loading text={t("loading")} /></Panel>;
  if (q.isError || !a) {
    const notFound = q.error instanceof ApiError && q.error.status === 404;
    return (
      <Panel label={code}>
        {back}
        <ErrorBox message={notFound ? t("airport.notFound") : t("error.generic")} onRetry={notFound ? undefined : () => q.refetch()} retryLabel={t("error.retry")} />
      </Panel>
    );
  }

  const hours = a.by_hour.filter((h) => h.flights >= (country === "us" ? 100 : 40) && h.hour >= 5);
  const worst = hours.reduce((x, y) => (y.late > x.late ? y : x), hours[0]);
  const best = hours.reduce((x, y) => (y.late < x.late ? y : x), hours[0]);
  const [city, state] = a.city.split(", ");

  return (
    <Panel label={`${a.code} ${a.city}`}>
      {back}
      <div>
        <p className="text-sm font-bold text-soft">
          {city}
          {state ? `, ${state}` : ""}
        </p>
        <h1 className="mt-0.5 font-display text-[40px] leading-[1.05] font-bold">
          {a.code} · {a.name.replace(/ (International )?Airport$/, "")}
        </h1>
      </div>
      <div className="flex items-baseline gap-4">
        <p className="font-mono text-[44px] font-bold whitespace-nowrap" style={{ color: riskColor(a.late) }}>
          {pct(a.late, lang, 1)}
        </p>
        <p className="text-sm leading-snug text-soft">
          {t("airport.share", { n: num(a.flights, lang), month: monthName(a.month, lang), base: pct(a.base_rate, lang, 1) })}
        </p>
      </div>
      <div>
        <h2 className="mb-2 text-base font-bold">{t("airport.byHour")}</h2>
        <HourBars rows={a.by_hour} label={t("airport.byHour")} />
        {worst && best && (
          <p className="mt-1 text-[13px] text-soft">
            {t("airport.worst", { h: hourLabel(worst.hour, lang), v: pct(worst.late, lang), bh: hourLabel(best.hour, lang), bv: pct(best.late, lang) })}
          </p>
        )}
      </div>
      <div>
        <h2 className="mb-1 text-base font-bold">{t("airport.dests")}</h2>
        <ul className="m-0 list-none p-0">
          {a.destinations.slice(0, 6).map((d) => (
            <li key={d.code}>
              <MorphLink
                to={searchToUrl(country, { ...defaultSearch(country), from: a.code, to: d.code })}
                grow="li"
                into=".vol"
                className="grid grid-cols-[52px_minmax(0,1fr)_64px] items-center gap-3 border-t border-line py-2 text-ink no-underline hover:bg-paper"
              >
                <span className="font-mono text-[15px] font-bold">{d.code}</span>
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold">{d.city}</span>
                  <span className="mt-1 block h-1.5 rounded-full bg-line">
                    <span className="block h-full rounded-full" style={{ width: `${Math.min(100, (d.late / 0.55) * 100)}%`, background: riskColor(d.late) }} />
                  </span>
                </span>
                <span className="text-right font-mono text-[15px] font-bold">{pct(d.late, lang)}</span>
              </MorphLink>
            </li>
          ))}
        </ul>
      </div>
      <Link
        to={searchToUrl(country, { ...defaultSearch(country), from: a.code, to: a.destinations[0]?.code ?? defaultSearch(country).to })}
        className="flex min-h-[52px] items-center justify-center gap-3 rounded-2xl bg-ink text-base font-bold text-paper no-underline"
      >
        {t("airport.predict", { code: a.code })} <Icon name="arrow" size={18} />
      </Link>
    </Panel>
  );
}
