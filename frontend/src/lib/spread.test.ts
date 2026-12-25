import { placeLabels, spread } from "./spread";

const at = (...p: [string, number, number][]) => new Map(p.map(([k, x, y]) => [k, [x, y] as [number, number]]));

it("écarte les cercles qui se cachent et ne touche pas aux autres", () => {
  const out = spread(at(["GRU", 100, 100], ["CGH", 103, 102], ["POA", 300, 300]), () => 10);
  const [g, c] = [out.get("GRU")!, out.get("CGH")!];
  expect(Math.hypot(g[0] - c[0], g[1] - c[1])).toBeGreaterThan(15);
  expect(out.get("POA")).toEqual([300, 300]);
});

it("écrit un code à gauche si la droite est prise, et l'omet sans place", () => {
  const r = () => 10;
  const pts = at(["GRU", 100, 100], ["CGH", 102, 104], ["VCP", 101, 98]);
  expect(placeLabels(["GRU", "CGH", "VCP"], pts, r).map((l) => l.code)).toEqual(["GRU", "CGH"]);
  expect(placeLabels(["GRU", "CGH", "VCP"], pts, r, ["VCP"])).toHaveLength(3);
});
