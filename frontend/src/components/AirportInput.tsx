import { useId, useMemo, useState } from "react";
import type { MapAirport } from "../lib/api";
import { matchAirports } from "../lib/airports";
import { useI18n } from "../lib/i18n";

interface Props {
  label: string;
  airports: MapAirport[];
  value: string;
  onChange: (code: string) => void;
}

/** Champ avec liste de suggestions (combobox accessible : flèches, Entrée, Échap). */
export function AirportInput({ label, airports, value, onChange }: Props) {
  const { t } = useI18n();
  const id = useId();
  const selected = airports.find((a) => a.code === value);
  const [text, setText] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const shown = text ?? (selected ? `${selected.code} · ${selected.city.split(",")[0]}` : value);
  const options = useMemo(() => matchAirports(airports, text ?? ""), [airports, text]);

  const pick = (a: MapAirport) => {
    onChange(a.code);
    setText(null);
    setOpen(false);
  };

  return (
    <div className="relative flex min-w-0 flex-1 flex-col gap-1">
      <label htmlFor={id} className="text-[13px] font-semibold text-soft">
        {label}
      </label>
      <input
        id={id}
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={open && options[active] ? `${id}-${options[active].code}` : undefined}
        autoComplete="off"
        placeholder={t("form.placeholder")}
        value={shown}
        onFocus={(e) => {
          e.target.select();
          setOpen(true);
        }}
        onChange={(e) => {
          setText(e.target.value);
          setActive(0);
          setOpen(true);
        }}
        onBlur={() => {
          setOpen(false);
          setText(null);
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setOpen(true);
            setActive((i) => Math.min(i + 1, options.length - 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setActive((i) => Math.max(i - 1, 0));
          } else if (e.key === "Enter" && open && options[active]) {
            e.preventDefault();
            pick(options[active]);
          } else if (e.key === "Escape") {
            setOpen(false);
            setText(null);
          }
        }}
        className="min-h-12 w-full min-w-0 rounded-xl border-[1.5px] border-line bg-card px-3 text-base font-semibold text-ink outline-none focus:border-ink"
      />
      {open && (
        <ul id={`${id}-list`} role="listbox" aria-label={label} className="absolute top-full z-30 mt-1 max-h-72 w-72 max-w-[85vw] overflow-auto rounded-xl border border-line bg-card py-1 shadow-xl">
          {options.length === 0 && <li className="px-3 py-2.5 text-sm text-soft">{t("form.noMatch")}</li>}
          {options.map((a, i) => (
            <li
              key={a.code}
              id={`${id}-${a.code}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(a);
              }}
              onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer items-baseline gap-3 px-3 py-2.5 ${i === active ? "bg-paper" : ""}`}
            >
              <span className="w-10 font-mono text-sm font-bold">{a.code}</span>
              <span className="min-w-0">
                <span className="block truncate text-[15px] font-semibold">{a.city}</span>
                <span className="block truncate text-xs text-soft">{a.name}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
