import { monthName } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { riskColor } from "../lib/risk";

export function Legend({ month }: { month: string }) {
  const { t, lang } = useI18n();
  const stops = [0.12, 0.17, 0.21, 0.25, 0.29, 0.33, 0.37];
  const ticks = lang === "fr" ? ["15 %", "25 %", "35 %"] : ["15%", "25%", "35%"];
  return (
    <div className="pointer-events-none absolute bottom-4 right-4 hidden w-64 rounded-2xl bg-card/95 p-4 text-[13px] text-soft shadow-lg md:block">
      <p className="mb-2 font-bold text-ink">{t("legend.title", { month: monthName(month, lang) })}</p>
      <div className="flex overflow-hidden rounded-full">
        {stops.map((v) => (
          <span key={v} className="h-2 flex-1" style={{ background: riskColor(v) }} />
        ))}
      </div>
      <div className="mt-1 flex justify-between font-mono text-xs">
        {ticks.map((x) => (
          <span key={x}>{x}</span>
        ))}
      </div>
      <p className="mt-2">{t("legend.size")}</p>
    </div>
  );
}
