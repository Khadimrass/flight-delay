type Point = [number, number];

/**
 * Écarte les cercles qui se cachent (trois aéroports à São Paulo, deux à Rio) : chacun reste visible et cliquable.
 * `overlap` : part du rayon cumulé qui doit séparer deux centres.
 */
export function spread(points: Map<string, Point>, radius: (code: string) => number, overlap = 0.8): Map<string, Point> {
  const out = new Map([...points].map(([k, p]) => [k, [...p] as Point]));
  const list = [...out];
  for (let turn = 0; turn < 40; turn++) {
    let moved = false;
    for (let i = 0; i < list.length; i++) {
      for (let j = i + 1; j < list.length; j++) {
        const [a, p] = list[i];
        const [b, q] = list[j];
        const min = (radius(a) + radius(b)) * overlap;
        const dx = q[0] - p[0];
        const dy = q[1] - p[1];
        const d = Math.hypot(dx, dy);
        if (d >= min - 0.1) continue;
        const [ux, uy] = d < 0.01 ? [1, 0] : [dx / d, dy / d];
        const push = (min - d) / 2;
        p[0] -= ux * push;
        p[1] -= uy * push;
        q[0] += ux * push;
        q[1] += uy * push;
        moved = true;
      }
    }
    if (!moved) break;
  }
  return out;
}

/** Place chaque code à droite de son cercle, sinon à gauche ; sans place libre, il n'est pas écrit (sauf s'il est indispensable). */
export function placeLabels(codes: string[], points: Map<string, Point>, radius: (code: string) => number, always: string[] = []) {
  const placed: { code: string; x: number; y: number }[] = [];
  const width = 32;
  for (const code of codes) {
    const p = points.get(code);
    if (!p) continue;
    const free = (x: number, y: number) => placed.every((l) => Math.abs(l.x - x) > width || Math.abs(l.y - y) > 14);
    const spots: Point[] = [
      [p[0] + radius(code) + 3, p[1] + 4],
      [p[0] - radius(code) - 3 - width, p[1] + 4],
    ];
    const spot = spots.find(([x, y]) => free(x, y)) ?? (always.includes(code) ? spots[0] : undefined);
    if (spot) placed.push({ code, x: spot[0], y: spot[1] });
  }
  return placed;
}
