import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { defaultSearch, searchToUrl, type SearchValues } from "../lib/search";
import { useI18n } from "../lib/i18n";
import { AirportInput } from "./AirportInput";
import { Icon } from "./Icon";

const field = "min-h-12 w-full min-w-0 rounded-xl border-[1.5px] border-line bg-card px-3 text-base font-semibold text-ink outline-none focus:border-ink";
const label = "flex min-w-0 flex-1 flex-col gap-1 text-[13px] font-semibold text-soft";

export function SearchForm({ initial }: { initial?: Partial<SearchValues> }) {
  const { t, country } = useI18n();
  const navigate = useNavigate();
  const map = useQuery({ queryKey: ["map", country], queryFn: () => api.map(country), staleTime: Infinity });
  const meta = useQuery({ queryKey: ["meta", country], queryFn: () => api.meta(country), staleTime: Infinity });
  const [v, setV] = useState<SearchValues>({ ...defaultSearch(country), ...initial });
  const [error, setError] = useState<string | null>(null);
  const [turns, setTurns] = useState(0);
  const airports = map.data?.airports ?? [];
  const set = (patch: Partial<SearchValues>) => setV((x) => ({ ...x, ...patch }));

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const codes = new Set(airports.map((a) => a.code));
    if (!codes.has(v.from) || !codes.has(v.to)) return setError(t("form.pickAirport"));
    if (v.from === v.to) return setError(t("form.sameAirport"));
    setError(null);
    navigate(searchToUrl(country, v));
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3" noValidate>
      <div className="flex items-end gap-2">
        <AirportInput label={t("form.from")} airports={airports} value={v.from} onChange={(from) => set({ from })} />
        <button
          type="button"
          aria-label={t("form.swap")}
          onClick={() => {
            set({ from: v.to, to: v.from });
            setTurns((n) => n + 1);
          }}
          className="flex h-12 w-11 flex-none items-center justify-center rounded-xl border-[1.5px] border-line bg-card text-ink"
        >
          <span className="flex transition-transform duration-300" style={{ transform: `rotate(${turns * 180}deg)` }}>
            <Icon name="swap" size={18} />
          </span>
        </button>
        <AirportInput label={t("form.to")} airports={airports} value={v.to} onChange={(to) => set({ to })} />
      </div>
      <div className="flex gap-2">
        <label className={`${label} flex-[1.3]`}>
          {t("form.date")}
          <input type="date" required value={v.date} onChange={(e) => set({ date: e.target.value })} className={field} />
        </label>
        <label className={label}>
          {t("form.time")}
          <input type="time" required value={v.time} onChange={(e) => set({ time: e.target.value })} className={field} />
        </label>
      </div>
      <label className={label}>
        {t("form.carrier")}
        <select value={v.carrier} onChange={(e) => set({ carrier: e.target.value })} className={field}>
          {(meta.data?.carriers ?? [{ code: v.carrier, name: v.carrier }]).map((c) => (
            <option key={c.code} value={c.code}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      {error && (
        <p role="alert" className="text-sm font-semibold text-high-ink">
          {error}
        </p>
      )}
      <button className="flex min-h-[54px] items-center justify-center gap-3 rounded-2xl bg-ink text-[17px] font-bold text-paper transition-transform active:scale-[0.99]">
        {t("form.submit")} <Icon name="arrow" size={18} />
      </button>
    </form>
  );
}
