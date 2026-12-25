import { inCountry, type Country } from "./country";
import { addDays } from "./format";

export interface SearchValues {
  from: string;
  to: string;
  date: string;
  time: string;
  carrier: string;
}

const EXAMPLE: Record<Country, Pick<SearchValues, "from" | "to" | "carrier">> = {
  us: { from: "ORD", to: "LGA", carrier: "UA" },
  br: { from: "CGH", to: "SDU", carrier: "TAM" },
};

export const defaultSearch = (country: Country): SearchValues => ({ ...EXAMPLE[country], date: addDays(21), time: "18:30" });

export function searchToUrl(country: Country, v: SearchValues): string {
  return `${inCountry(country, "/prediction")}?${new URLSearchParams({ from: v.from, to: v.to, date: v.date, time: v.time, carrier: v.carrier })}`;
}
