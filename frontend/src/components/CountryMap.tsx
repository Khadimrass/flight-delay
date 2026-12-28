import { geoAlbersUsa, geoMercator, geoPath, type GeoPermissibleObjects } from "d3-geo";
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { feature, mesh } from "topojson-client";
import type { GeometryCollection, Topology } from "topojson-specification";
import brTopo from "../assets/br-states.json";
import usTopo from "../assets/us-states.json";
import type { MapAirport } from "../lib/api";
import { inCountry, type Country } from "../lib/country";
import { cityOnly, labelled, monthName, num, pct } from "../lib/format";
import { useI18n } from "../lib/i18n";
import { riskColor } from "../lib/risk";
import { placeLabels, spread } from "../lib/spread";

function shapes(json: unknown) {
  const topo = json as Topology<{ nation: GeometryCollection; states: GeometryCollection }>;
  return {
    nation: feature(topo, topo.objects.nation) as GeoPermissibleObjects,
    states: mesh(topo, topo.objects.states, (a, b) => a !== b) as GeoPermissibleObjects,
  };
}

const MAPS = {
  us: { ...shapes(usTopo), projection: geoAlbersUsa },
  br: { ...shapes(brTopo), projection: geoMercator },
};

export interface MapLine {
  o: string;
  d: string;
  color: string;
  width?: number;
  opacity?: number;
}

export interface MapScene {
  lines: MapLine[];
  focus?: string;
  dim?: boolean;
  labels?: string[];
  /** Route parcourue par un avion animé */
  plane?: { o: string; d: string };
  hideLegend?: boolean;
}

interface Props {
  country: Country;
  airports: MapAirport[];
  scene: MapScene;
  month: string;
  /** Marges intérieures : la carte évite le panneau posé dessus */
  padding: { top: number; right: number; bottom: number; left: number };
}

function arc([x1, y1]: [number, number], [x2, y2]: [number, number], bend = 0.18) {
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2;
  const dx = x2 - x1;
  const dy = y2 - y1;
  let cx = mx - dy * bend;
  let cy = my + dx * bend;
  if (cy > my) {
    cx = mx + dy * bend;
    cy = my - dx * bend;
  }
  return { d: `M${x1} ${y1} Q${cx} ${cy} ${x2} ${y2}`, mid: [(x1 + 2 * cx + x2) / 4, (y1 + 2 * cy + y2) / 4] as [number, number] };
}

/** Carte d'un pays : aéroports colorés selon leur taux de retard, routes en arcs. */
export function CountryMap({ country, airports, scene, month, padding }: Props) {
  const { t, lang } = useI18n();
  const reduce = useReducedMotion();
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [hover, setHover] = useState<string | null>(null);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setSize({ w: entry.contentRect.width, h: entry.contentRect.height }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const { nation, states, projection } = MAPS[country];
  const scale = Math.min(1, Math.max(0.55, size.w / 1300));
  const radius = useMemo(() => {
    const maxFlights = airports[0]?.flights ?? 1;
    const all = new Map(airports.map((a) => [a.code, (3 + 13 * Math.sqrt(a.flights / maxFlights)) * scale]));
    return (code: string) => all.get(code) ?? 0;
  }, [airports, scale]);
  const { path, points } = useMemo(() => {
    const { w, h } = size;
    const extent: [[number, number], [number, number]] = [
      [padding.left, padding.top],
      [Math.max(padding.left + 50, w - padding.right), Math.max(padding.top + 50, h - padding.bottom)],
    ];
    const proj = projection().fitExtent(extent, nation);
    const pts = new Map<string, [number, number]>();
    for (const a of airports) {
      const p = proj([a.lon, a.lat]);
      if (p) pts.set(a.code, [Math.round(p[0] * 10) / 10, Math.round(p[1] * 10) / 10]);
    }
    return { path: geoPath(proj), points: country === "br" ? spread(pts, radius) : pts };
  }, [size, airports, country, radius, nation, projection, padding.left, padding.top, padding.right, padding.bottom]);

  const focusable = new Set(airports.slice(0, 40).map((a) => a.code));
  const labels = placeLabels(scene.labels ?? [], points, radius, [scene.focus ?? "", scene.plane?.o ?? "", scene.plane?.d ?? ""]);
  const hovered = hover ? airports.find((a) => a.code === hover) : undefined;
  const hp = hover ? points.get(hover) : undefined;
  const planeArc = scene.plane && points.get(scene.plane.o) && points.get(scene.plane.d) ? arc(points.get(scene.plane.o)!, points.get(scene.plane.d)!) : null;

  return (
    <div ref={box} className="absolute inset-0 overflow-hidden bg-paper">
      {size.w > 0 && (
        <svg role="img" aria-label={t("map.label")} width={size.w} height={size.h} className="block">
          <path d={path(nation) ?? ""} fill="var(--land)" stroke="var(--land-border)" strokeWidth={1} />
          <path d={path(states) ?? ""} fill="none" stroke="var(--state-border)" strokeWidth={1.2} />

          {scene.lines.map((l) => {
            const p = points.get(l.o);
            const q = points.get(l.d);
            if (!p || !q) return null;
            return (
              <motion.path
                key={`${l.o}-${l.d}-${l.color}`}
                d={arc(p, q).d}
                fill="none"
                stroke={l.color}
                strokeWidth={l.width ?? 1.3}
                strokeLinecap="round"
                initial={reduce ? false : { pathLength: 0, opacity: 0 }}
                animate={{ pathLength: 1, opacity: l.opacity ?? 0.5 }}
                transition={{ duration: 0.9, ease: "easeOut" }}
              />
            );
          })}

          {[...airports].reverse().map((a) => {
            const p = points.get(a.code);
            if (!p) return null;
            const faded = scene.dim && a.code !== scene.focus && !scene.labels?.includes(a.code);
            const circle = (
              <circle
                cx={p[0]}
                cy={p[1]}
                r={radius(a.code)}
                fill={riskColor(a.late)}
                fillOpacity={faded ? 0.3 : 0.92}
                stroke="var(--card)"
                strokeWidth={1.5}
                onMouseEnter={() => setHover(a.code)}
                onMouseLeave={() => setHover((h) => (h === a.code ? null : h))}
                style={{ cursor: "pointer" }}
              />
            );
            return focusable.has(a.code) ? (
              <Link
                key={a.code}
                to={inCountry(country, `/aeroport/${a.code}`)}
                aria-label={labelled(`${a.code}, ${a.city}`, pct(a.late, lang), lang)}
                onFocus={() => setHover(a.code)}
                onBlur={() => setHover(null)}
              >
                {circle}
              </Link>
            ) : (
              <Link key={a.code} to={inCountry(country, `/aeroport/${a.code}`)} tabIndex={-1} aria-hidden="true">
                {circle}
              </Link>
            );
          })}

          {labels.map(({ code, x, y }) => (
            <text
              key={code}
              x={x}
              y={y}
              fontSize={13}
              fontWeight={700}
              fill="var(--ink)"
              stroke="var(--paper)"
              strokeWidth={3}
              paintOrder="stroke"
              className="pointer-events-none font-sans"
            >
              {code}
            </text>
          ))}

          {scene.focus && points.get(scene.focus) && (
            <g className="pointer-events-none" stroke="var(--ink)" fill="none">
              <circle cx={points.get(scene.focus)![0]} cy={points.get(scene.focus)![1]} r={24} strokeWidth={2} />
              <circle cx={points.get(scene.focus)![0]} cy={points.get(scene.focus)![1]} r={34} strokeWidth={1} opacity={0.35} />
            </g>
          )}

          {planeArc && (
            <g className="pointer-events-none" transform={reduce ? `translate(${planeArc.mid[0]} ${planeArc.mid[1]})` : undefined}>
              {!reduce && <animateMotion dur="5s" repeatCount="indefinite" rotate="auto" path={planeArc.d} />}
              <circle r={15} fill="var(--ink)" />
              <g transform="translate(-9 -9) scale(0.75) rotate(90 12 12)" stroke="var(--paper)" fill="none" strokeWidth={1.9} strokeLinejoin="round">
                <path d="M21 15.5v-2l-8-5V3.5a1.5 1.5 0 0 0-3 0v5l-8 5v2l8-2.5V18l-2 1.5V21l3.5-1 3.5 1v-1.5L13 18v-5z" />
              </g>
            </g>
          )}
        </svg>
      )}

      {hovered && hp && (
        <div
          role="status"
          className="pointer-events-none absolute z-10 w-56 rounded-2xl bg-ink p-4 text-paper shadow-xl"
          style={{ left: Math.min(hp[0] + 20, size.w - 236), top: Math.max(8, hp[1] - 120) }}
        >
          <p className="text-[13px] opacity-80">
            {hovered.code} · {cityOnly(hovered.city)}
          </p>
          <p className="font-mono text-[26px] font-bold" style={{ color: riskColor(hovered.late) }}>
            {pct(hovered.late, lang)}
          </p>
          <p className="text-[13px] opacity-90">{t("tooltip.share", { n: num(hovered.flights, lang), month: monthName(month, lang) })}</p>
        </div>
      )}
    </div>
  );
}
