import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Outlet } from "react-router-dom";
import { api } from "../lib/api";
import { SceneCtx } from "../lib/mapScene";
import { useMediaQuery } from "../lib/useMediaQuery";
import { Header } from "./Header";
import { Legend } from "./Legend";
import { UsMap, type MapScene } from "./UsMap";

/** Mise en page des écrans « carte » : la carte reste en place quand on passe d'un écran à l'autre. */
export function MapShell() {
  const map = useQuery({ queryKey: ["map"], queryFn: api.map, staleTime: Infinity });
  const [scene, setScene] = useState<MapScene>({ lines: [] });
  const desktop = useMediaQuery("(min-width: 768px)");
  const padding = desktop ? { top: 60, right: 40, bottom: 110, left: 500 } : { top: 16, right: 12, bottom: 16, left: 12 };

  return (
    <SceneCtx.Provider value={setScene}>
      <div className="flex min-h-dvh flex-col bg-paper text-ink">
        <Header />
        <div className="relative flex flex-1 flex-col md:min-h-[760px] md:block">
          <div className="relative h-[300px] md:absolute md:inset-0 md:h-auto">
            {map.data && <UsMap airports={map.data.airports} scene={scene} month={map.data.month} padding={padding} />}
            {map.data && !scene.hideLegend && <Legend month={map.data.month} />}
          </div>
          <div className="relative z-10 -mt-6 flex flex-1 md:absolute md:inset-y-0 md:left-0 md:mt-0 md:w-[480px] md:p-6">
            <Outlet />
          </div>
        </div>
      </div>
    </SceneCtx.Provider>
  );
}
