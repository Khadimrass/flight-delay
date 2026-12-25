import { createContext, useContext, useEffect, type Dispatch, type SetStateAction } from "react";
import type { MapScene } from "../components/CountryMap";

export const SceneCtx = createContext<Dispatch<SetStateAction<MapScene>> | null>(null);

/** Une page posée sur la carte choisit ce que la carte montre (routes, aéroport mis en avant…). */
export function useMapScene(scene: MapScene, deps: unknown[]) {
  const set = useContext(SceneCtx);
  useEffect(() => {
    set?.(scene);
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps
}
