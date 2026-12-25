/** Échelle de couleur du risque (vert d'eau → ambre → magenta) et niveaux de risque. */

const STOPS: [number, string][] = [
  [0.15, "#0e9f8e"],
  [0.25, "#e19a2e"],
  [0.35, "#c8326b"],
];

function mix(a: string, b: string, t: number): string {
  const pa = [1, 3, 5].map((i) => parseInt(a.slice(i, i + 2), 16));
  const pb = [1, 3, 5].map((i) => parseInt(b.slice(i, i + 2), 16));
  return `#${pa.map((x, i) => Math.round(x + (pb[i] - x) * t).toString(16).padStart(2, "0")).join("")}`;
}

/** Couleur d'un taux de retard (0 à 1). */
export function riskColor(v: number): string {
  if (v <= STOPS[0][0]) return STOPS[0][1];
  for (let i = 1; i < STOPS.length; i++) {
    const [x1, c1] = STOPS[i];
    const [x0, c0] = STOPS[i - 1];
    if (v <= x1) return mix(c0, c1, (v - x0) / (x1 - x0));
  }
  return STOPS[STOPS.length - 1][1];
}

export type Level = "low" | "medium" | "high";

/** Niveau d'un risque comparé à la moyenne des vols. */
export function riskLevel(risk: number, base: number): Level {
  if (risk >= base * 1.5) return "high";
  if (risk <= base * 0.7) return "low";
  return "medium";
}

/** « Plus d'un vol sur 4 » : la fraction simple la plus proche, sous la forme 1 sur n. */
export function oneIn(risk: number): number {
  return Math.max(1, Math.round(1 / Math.max(risk, 0.01)));
}

/** Les probabilités annoncées sont-elles trop basses, trop hautes ou justes, à 1,5 point près en moyenne ? */
export function calibration(rows: { predicted: number; observed: number; n: number }[]): "low" | "high" | "fair" {
  const flights = rows.reduce((t, r) => t + r.n, 0) || 1;
  const gap = rows.reduce((t, r) => t + (r.predicted - r.observed) * r.n, 0) / flights;
  return gap < -0.015 ? "low" : gap > 0.015 ? "high" : "fair";
}
