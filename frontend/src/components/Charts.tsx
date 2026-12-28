import type { Factor, Lang } from "../lib/api";
import { hourLabel, labelled, pct } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { riskColor } from "../lib/risk";

/** Taux de retard par heure de départ (barres colorées selon le risque). */
export function HourBars({ rows, label }: { rows: { hour: number; late: number; flights: number }[]; label: string }) {
  const { lang } = useI18n();
  const data = rows.filter((r) => r.hour >= 5 && r.flights >= 20);
  const W = 364;
  const H = 120;
  const max = Math.max(...data.map((r) => r.late), 0.01) * 1.1;
  const step = W / Math.max(data.length, 1);
  return (
    <svg role="img" aria-label={label} viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full">
      {data.map((r, i) => {
        const bh = ((H - 20) * r.late) / max;
        const x = i * step + step * 0.15;
        return (
          <g key={r.hour}>
            <rect x={x} y={H - 20 - bh} width={step * 0.7} height={bh} rx={2} fill={riskColor(r.late)}>
              <title>{labelled(hourLabel(r.hour, lang), pct(r.late, lang), lang)}</title>
            </rect>
            {r.hour % 3 === 0 && (
              <text x={x + step * 0.35} y={H - 4} textAnchor="middle" fontSize={11} fill="var(--soft)">
                {hourLabel(r.hour, lang)}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

/** Jauge ronde du risque, avec un trait à la moyenne des vols. */
export function RiskDonut({ risk, base, size = 132 }: { risk: number; base: number; size?: number }) {
  const { lang } = useI18n();
  const stroke = size * 0.106;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const a = 2 * Math.PI * base - Math.PI / 2;
  const inner = r - stroke / 2 - 3;
  const outer = r + stroke / 2 + 3;
  return (
    <svg role="img" aria-label={pct(risk, lang)} width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="flex-none">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--line)" strokeWidth={stroke} />
      <circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke={riskColor(risk)}
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeDasharray={`${c * Math.min(risk, 1)} ${c}`}
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
        style={{ transition: "stroke-dasharray 0.6s ease" }}
      />
      <line
        x1={size / 2 + inner * Math.cos(a)}
        y1={size / 2 + inner * Math.sin(a)}
        x2={size / 2 + outer * Math.cos(a)}
        y2={size / 2 + outer * Math.sin(a)}
        stroke="var(--ink)"
        strokeWidth={2}
      />
      <text x={size / 2} y={size / 2 + size * 0.07} textAnchor="middle" fontSize={size * 0.2} fontWeight={700} fill="var(--ink)" className="font-mono">
        {pct(risk, lang)}
      </text>
    </svg>
  );
}

/** Facteurs qui font monter ou baisser le risque (contributions du modèle). */
export function FactorList({ factors, limit = 6 }: { factors: Factor[]; limit?: number }) {
  const { t } = useI18n();
  const shown = factors.slice(0, limit);
  const max = Math.max(...shown.map((f) => Math.abs(f.effect)), 0.01);
  return (
    <div>
      <ul className="m-0 list-none p-0">
        {shown.map((f) => {
          const up = f.effect > 0;
          const w = (Math.abs(f.effect) / max) * 50;
          return (
            <li key={f.key} className="grid grid-cols-[minmax(0,1fr)_128px] items-center gap-3 border-t border-line py-2">
              <span className="min-w-0">
                <span className="block text-sm font-bold">{f.label}</span>
                <span className="block text-[13px] text-soft">{f.value}</span>
              </span>
              <span
                role="img"
                aria-label={up ? t("pred.increase") : t("pred.decrease")}
                className="relative h-4 bg-[linear-gradient(var(--line),var(--line))] bg-[length:1px_100%] bg-center bg-no-repeat"
              >
                <span
                  className={`absolute top-[3px] h-2.5 rounded-[3px] ${up ? "left-1/2 bg-high" : "right-1/2 bg-low"}`}
                  style={{ width: `${w}%` }}
                />
              </span>
            </li>
          );
        })}
      </ul>
      <p className="mt-2 flex justify-between text-xs font-bold">
        <span className="text-low-ink">← {t("pred.decrease")}</span>
        <span className="text-high-ink">
          {t("pred.increase")} →
        </span>
      </p>
    </div>
  );
}

interface CurveProps {
  hours: { hour: number; risk: number }[];
  current: number;
  base: number;
  lang: Lang;
  onPick: (hour: number) => void;
}

/** Risque selon l'heure de départ sur la même route ; un clic sur un point recalcule à cette heure. */
export function HourCurve({ hours, current, base, lang, onPick }: CurveProps) {
  const { t } = useI18n();
  const W = 364;
  const H = 140;
  const first = hours[0]?.hour ?? 5;
  const last = hours.at(-1)?.hour ?? 23;
  const max = Math.max(0.35, ...hours.map((h) => h.risk)) * 1.08;
  const x = (h: number) => 12 + ((h - first) / Math.max(last - first, 1)) * (W - 24);
  const y = (v: number) => 10 + (H - 36) * (1 - v / max);
  const pts = hours.map((h) => `${x(h.hour)},${y(h.risk)}`).join(" ");
  const best = hours.reduce((a, b) => (b.risk < a.risk ? b : a), hours[0]);
  return (
    <svg role="group" aria-label={t("pred.hours")} viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full overflow-visible">
      <line x1={12} x2={W - 12} y1={y(base)} y2={y(base)} stroke="var(--soft)" strokeDasharray="3 4" />
      <text x={14} y={y(base) - 6} textAnchor="start" fontSize={11} fill="var(--soft)">
        {t("pred.average", { v: pct(base, lang) })}
      </text>
      <polygon points={`${x(first)},${y(0)} ${pts} ${x(last)},${y(0)}`} fill="var(--color-high)" fillOpacity={0.12} />
      <polyline points={pts} fill="none" stroke="var(--color-high)" strokeWidth={2.5} strokeLinejoin="round" />
      <line x1={12} x2={W - 12} y1={y(0)} y2={y(0)} stroke="var(--line)" />
      {hours.map((h) => {
        const isCur = h.hour === current;
        const isBest = best && h.hour === best.hour;
        const label = t("pred.hourAria", { h: hourLabel(h.hour, lang), v: pct(h.risk, lang) });
        return (
          <g
            key={h.hour}
            role="button"
            tabIndex={0}
            aria-label={label}
            aria-pressed={isCur}
            onClick={() => onPick(h.hour)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onPick(h.hour);
              }
            }}
            className="cursor-pointer outline-none [&:focus-visible>circle:last-child]:stroke-[var(--accent)]"
          >
            <circle cx={x(h.hour)} cy={y(h.risk)} r={12} fill="transparent" />
            <circle
              cx={x(h.hour)}
              cy={y(h.risk)}
              r={isCur ? 6.5 : isBest ? 5.5 : 3}
              fill={isCur ? "var(--ink)" : isBest ? "var(--color-low)" : "var(--color-high)"}
              stroke="var(--card)"
              strokeWidth={isCur || isBest ? 2 : 1}
            />
          </g>
        );
      })}
      {[6, 10, 14, 18, 22].map((h) => (
        <text key={h} x={x(h)} y={H - 6} textAnchor="middle" fontSize={11} fill="var(--soft)">
          {hourLabel(h, lang)}
        </text>
      ))}
    </svg>
  );
}
