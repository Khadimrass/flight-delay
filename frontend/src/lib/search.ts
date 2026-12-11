import { addDays } from "./format";

export interface SearchValues {
  from: string;
  to: string;
  date: string;
  time: string;
  carrier: string;
}

export const defaultSearch = (): SearchValues => ({ from: "ORD", to: "LGA", date: addDays(21), time: "18:30", carrier: "UA" });

export function searchToUrl(v: SearchValues): string {
  return `/prediction?${new URLSearchParams({ from: v.from, to: v.to, date: v.date, time: v.time, carrier: v.carrier })}`;
}
