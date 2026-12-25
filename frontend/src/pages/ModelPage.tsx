import { useQueries } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { CountrySwitch } from "../components/CountrySwitch";
import { Header } from "../components/Header";
import { Icon } from "../components/Icon";
import { ErrorBox, Loading } from "../components/Panel";
import { api } from "../lib/api";
import { monthName, num, pct } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { calibration } from "../lib/risk";

function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-[20px] border border-line bg-card p-6 ${className}`}>{children}</section>;
}

function Bars({ items, color }: { items: { label: string; value: number }[]; color: string }) {
  const { lang } = useI18n();
  const max = Math.max(...items.map((i) => i.value), 0.01);
  return (
    <ul className="m-0 list-none p-0">
      {items.map((i) => (
        <li key={i.label} className="grid grid-cols-[minmax(0,190px)_minmax(0,1fr)_52px] items-center gap-3 py-2">
          <span className="text-sm">{i.label}</span>
          <span className="h-3 rounded-[3px] bg-line/60">
            <span className="block h-full rounded-[3px]" style={{ width: `${(i.value / max) * 100}%`, background: color }} />
          </span>
          <span className="text-right font-mono text-[13px]">{pct(i.value, lang)}</span>
        </li>
      ))}
    </ul>
  );
}

export function ModelPage() {
  const { t, lang, country, feature, cause } = useI18n();
  const [stats, meta] = useQueries({
    queries: [
      { queryKey: ["stats", country], queryFn: () => api.stats(country), staleTime: Infinity },
      { queryKey: ["meta", country], queryFn: () => api.meta(country), staleTime: Infinity },
    ],
  });
  const s = stats.data;
  const m = s?.metrics;
  const causes = s?.stats.causes.filter((c) => c.share >= 0.01) ?? [];
  const month = m ? monthName(m.months.test, lang) : "";
  const dec = (v: number, digits = 3) => v.toLocaleString(lang === "fr" ? "fr-FR" : "en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });

  return (
    <div className="min-h-dvh bg-paper text-ink">
      <Header />
      <main className="mx-auto flex max-w-[1120px] flex-col gap-6 px-4 pt-12 pb-16 md:px-8">
        <CountrySwitch className="self-start lg:hidden" />
        <div className="max-w-[720px]">
          <p className="text-sm font-bold text-accent">{t("model.kicker")}</p>
          <h1 className="masked mt-2 font-display text-[44px] leading-[1.02] font-bold md:text-[52px]">{t("model.title")}</h1>
          <p className="mt-4 text-lg leading-relaxed text-soft">{t("model.intro")}</p>
        </div>

        {stats.isPending && <Loading text={t("loading")} />}
        {stats.isError && <ErrorBox message={t("error.generic")} onRetry={() => stats.refetch()} retryLabel={t("error.retry")} />}

        {s && m && (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              {[
                [dec(m.model.roc_auc), t("model.kpi.auc", { b: dec(m.baseline_carrier_hour.roc_auc) })],
                [pct(m.base_rate_test, lang, 1), t("model.kpi.base")],
                [pct(m.top10_late_rate, lang, 1), t("model.kpi.top")],
                [num(m.rows.test, lang), t("model.kpi.rows", { month })],
              ].map(([v, label]) => (
                <div key={label} className="rounded-[18px] border border-line bg-card p-6">
                  <p className="font-mono text-[28px] font-bold">{v}</p>
                  <p className="mt-2 text-sm leading-snug text-soft">{label}</p>
                </div>
              ))}
            </div>

            <Card>
              <h2 className="mb-4 text-xl font-bold">{t("model.steps")}</h2>
              <ol className="m-0 flex list-none flex-wrap gap-3 p-0">
                {([1, 2, 3, 4, 5] as const).map((i) => (
                  <li key={i} className="min-w-0 flex-[1_1_180px] rounded-2xl bg-paper p-4">
                    <p className="flex items-center gap-2 font-bold">
                      <span className="inline-flex size-[26px] items-center justify-center rounded-full bg-ink font-mono text-[13px] text-paper">{i}</span>
                      {t(`model.step${i}.t`)}
                    </p>
                    <p className="mt-2 text-sm leading-snug text-soft">{t(`model.step${i}.d`)}</p>
                  </li>
                ))}
              </ol>
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <h2 className="text-xl font-bold">{t("model.rel.title")}</h2>
                <p className="mt-2 mb-3 text-sm text-soft">{t("model.rel.sub", { month })}</p>
                <Reliability rows={m.reliability} />
                <p className="mt-3 flex gap-4 text-[13px] text-soft">
                  <span className="flex items-center gap-2">
                    <i className="inline-block size-3 rounded-sm bg-[#aeb9cb]" />
                    {t("model.rel.pred")}
                  </span>
                  <span className="flex items-center gap-2">
                    <i className="inline-block size-3 rounded-sm bg-high" />
                    {t("model.rel.obs")}
                  </span>
                </p>
                <p className="mt-3 text-sm leading-snug">{t(`model.rel.${calibration(m.reliability)}`)}</p>
              </Card>
              <Card>
                <h2 className="text-xl font-bold">{t("model.imp.title")}</h2>
                <p className="mt-2 mb-3 text-sm text-soft">{t("model.imp.sub")}</p>
                <Bars items={s.stats.importance.slice(0, 8).map((i) => ({ label: feature(i.feature), value: i.gain_share }))} color="var(--ink)" />
              </Card>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                {causes.length > 0 ? (
                  <>
                    <h2 className="text-xl font-bold">{t("model.causes.title")}</h2>
                    <p className="mt-2 mb-3 text-sm text-soft">{t("model.causes.sub", { month })}</p>
                    <Bars items={causes.map((c) => ({ label: cause(c.cause), value: c.share }))} color="var(--color-high)" />
                  </>
                ) : (
                  <>
                    <h2 className="text-xl font-bold">{t("model.noCauses.title")}</h2>
                    <p className="mt-3 text-[15px] leading-relaxed">{t("model.noCauses.d")}</p>
                  </>
                )}
              </Card>
              <Card>
                <h2 className="text-xl font-bold">{t("model.limits.title")}</h2>
                <ul className="mt-3 flex list-disc flex-col gap-2 pl-6 text-[15px] leading-relaxed">
                  <li>{t("model.limits.1")}</li>
                  <li>{t("model.limits.2")}</li>
                  <li>{t("model.limits.3", { auc: dec(m.model.roc_auc, 2) })}</li>
                </ul>
                <a href="https://github.com/Khadimrass/flight-delay" className="mt-4 inline-flex min-h-11 items-center gap-2 font-bold text-accent">
                  <Icon name="github" size={18} /> {t("model.code")}
                </a>
              </Card>
            </div>
            {meta.data && <p className="text-[13px] text-soft">{t("model.credit")}</p>}
          </>
        )}
      </main>
    </div>
  );
}

function Reliability({ rows }: { rows: { predicted: number; observed: number }[] }) {
  const { t, lang } = useI18n();
  const W = 520;
  const H = 250;
  const L = 40;
  const B = 28;
  const T = 10;
  const max = Math.max(0.55, ...rows.map((r) => Math.max(r.predicted, r.observed))) * 1.05;
  const bw = (W - L - 10) / rows.length;
  const y = (v: number) => T + (H - T - B) * (1 - v / max);
  return (
    <svg role="img" aria-label={t("model.rel.aria")} viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full">
      {[0, 0.1, 0.2, 0.3, 0.4, 0.5].map((v) => (
        <g key={v}>
          <line x1={L} x2={W - 10} y1={y(v)} y2={y(v)} stroke="var(--line)" />
          <text x={L - 6} y={y(v) + 4} textAnchor="end" fontSize={11} fill="var(--soft)">
            {pct(v, lang)}
          </text>
        </g>
      ))}
      {rows.map((r, i) => {
        const x = L + i * bw;
        return (
          <g key={i}>
            <rect x={x + bw * 0.12} y={y(r.predicted)} width={bw * 0.36} height={y(0) - y(r.predicted)} rx={2} fill="#aeb9cb" />
            <rect x={x + bw * 0.52} y={y(r.observed)} width={bw * 0.36} height={y(0) - y(r.observed)} rx={2} fill="var(--color-high)" />
            <text x={x + bw / 2} y={H - 8} textAnchor="middle" fontSize={11} fill="var(--soft)">
              {i + 1}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
