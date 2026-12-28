/** Accès à l'API FastAPI (même origine en production, proxy Vite en développement). */

import type { Country } from "./country";

export type Lang = "fr" | "en";

export interface Factor {
  key: string;
  label: string;
  value: string;
  effect: number;
}

export interface MapAirport {
  code: string;
  city: string;
  name: string;
  lat: number;
  lon: number;
  flights: number;
  late: number;
}

export interface Route {
  o: string;
  d: string;
  flights: number;
  late: number;
}

export interface MapData {
  month: string;
  base_rate: number;
  airports: MapAirport[];
  routes: Route[];
}

export interface AirportDetail {
  code: string;
  city: string;
  name: string;
  flights: number;
  late: number;
  cancelled: number;
  base_rate: number;
  month: string;
  by_hour: { hour: number; late: number; flights: number }[];
  destinations: { code: string; city: string; flights: number; late: number; risk: number }[];
  carriers: string[];
}

export interface Meta {
  months: { train: string[]; valid: string; test: string };
  carriers: { code: string; name: string }[];
  metrics: {
    rows: { train: number; valid: number; test: number };
    base_rate_test: number;
    model: Scores;
    baseline_carrier_hour: Scores;
    top10_late_rate: number;
  };
}

export interface Scores {
  roc_auc: number;
  pr_auc: number;
  brier: number;
  log_loss: number;
}

export interface PredictQuery {
  carrier: string;
  origin: string;
  dest: string;
  date: string;
  dep_time: string;
  lang: Lang;
  country: Country;
}

export interface Prediction {
  flight: {
    date: string;
    carrier: string;
    carrier_name: string;
    origin: string;
    origin_city: string;
    dest: string;
    dest_city: string;
    dep: string;
    arr: string;
  };
  risk: number;
  base_rate: number;
  factors: Factor[];
  carrier_on_route: number;
  route_flights: number;
  by_hour: { hour: number; risk: number }[];
}

export interface Stats {
  stats: {
    month: string;
    flights: number;
    late_rate: number;
    cancelled_rate: number;
    by_hour: { dep_hour: number; flights: number; observed: number; predicted: number }[];
    causes: { cause: string; share: number }[];
    importance: { feature: string; gain_share: number }[];
  };
  metrics: Meta["metrics"] & {
    months: Meta["months"];
    reliability: { predicted: number; observed: number; n: number }[];
  };
}

/** Le message vient du serveur, dans la langue demandée ; vide quand la requête elle-même est mal formée. */
export class ApiError extends Error {
  readonly status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof body.detail === "string" ? body.detail : "";
    throw new ApiError(detail, res.status);
  }
  return body as T;
}

const of = (country: Country) => (country === "us" ? "" : `?country=${country}`);

export const api = {
  countries: () => request<{ countries: Country[] }>("/api/countries"),
  meta: (c: Country) => request<Meta>(`/api/meta${of(c)}`),
  map: (c: Country) => request<MapData>(`/api/map${of(c)}`),
  airport: (c: Country, code: string) => request<AirportDetail>(`/api/airports/${encodeURIComponent(code)}${of(c)}`),
  stats: (c: Country) => request<Stats>(`/api/stats${of(c)}`),
  predict: (q: PredictQuery) =>
    request<Prediction>("/api/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(q) }),
};
