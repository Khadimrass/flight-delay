import type { Lang } from "./api";

const locale = (lang: Lang) => (lang === "fr" ? "fr-FR" : "en-US");

// Espaces insécables : « 22,9 % » ou « 31 805 » ne se coupent jamais en fin de ligne
const nbsp = (s: string) => s.replace(/[\u202f\u00a0 ]/g, "\u00a0");

export const pct = (v: number, lang: Lang, digits = 0) =>
  nbsp(`${(v * 100).toLocaleString(locale(lang), { minimumFractionDigits: digits, maximumFractionDigits: digits })}${lang === "fr" ? " %" : "%"}`);

export const num = (v: number, lang: Lang) => nbsp(v.toLocaleString(locale(lang)));

export const longDate = (iso: string, lang: Lang) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString(locale(lang), { weekday: "long", day: "numeric", month: "long", year: "numeric" });

export const monthName = (ym: string, lang: Lang) => {
  const [y, m] = ym.split("-").map(Number);
  return new Date(y, m - 1, 15).toLocaleDateString(locale(lang), { month: "long", year: "numeric" });
};

export const hourLabel = (h: number, lang: Lang) => (lang === "fr" ? `${h} h` : `${((h + 11) % 12) + 1} ${h < 12 ? "am" : "pm"}`);

/** « ORD : 22 % » en français, « ORD: 22% » en anglais. */
export const labelled = (name: string, value: string, lang: Lang) => `${name}${lang === "fr" ? "\u00a0: " : ": "}${value}`;

/** Ville sans l'État : « Chicago, IL » → « Chicago ». */
export const cityOnly = (city: string) => city.split(",")[0];

export function addDays(days: number): string {
  const d = new Date(Date.now() + days * 864e5);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
