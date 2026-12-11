import type { MapAirport } from "./api";

const norm = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

/** Aéroports dont le code, la ville ou le nom correspond à la saisie (les plus fréquentés d'abord). */
export function matchAirports(airports: MapAirport[], query: string, limit = 8): MapAirport[] {
  const q = norm(query.trim());
  if (!q) return airports.slice(0, limit);
  const scored = airports
    .map((a) => {
      const code = a.code.toLowerCase();
      const score = code === q ? 0 : code.startsWith(q) ? 1 : norm(a.city).startsWith(q) ? 2 : norm(`${a.city} ${a.name}`).includes(q) ? 3 : 9;
      return { a, score };
    })
    .filter((x) => x.score < 9);
  scored.sort((x, y) => x.score - y.score || y.a.flights - x.a.flights);
  return scored.slice(0, limit).map((x) => x.a);
}
