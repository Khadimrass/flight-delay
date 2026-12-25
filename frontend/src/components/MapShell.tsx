import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Outlet } from "react-router-dom";
import { api } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { SceneCtx } from "../lib/mapScene";
import { useMediaQuery } from "../lib/useMediaQuery";
import { Header } from "./Header";
import { Legend } from "./Legend";
import { CountryMap, type MapScene } from "./CountryMap";
import { CountrySwitch } from "./CountrySwitch";

/** Mise en page des écrans « carte » : la carte reste en place quand on passe d'un écran à l'autre. */
export function MapShell() {
  const { country } = useI18n();
  const map = useQuery({ queryKey: ["map", country], queryFn: () => api.map(country), staleTime: Infinity });
  const [scene, setScene] = useState<MapScene>({ lines: [] });
  const desktop = useMediaQuery("(min-width: 768px)");
  const wide = useMediaQuery("(min-width: 1280px)");
  // Le Brésil est haut et étroit : on le décale pour que la carte des heures, en bas à droite, ne le couvre pas
  const padding = desktop ? { top: 60, right: wide && country === "br" ? 300 : 40, bottom: 110, left: 500 } : { top: 68, right: 12, bottom: 34, left: 12 };

  return (
    <SceneCtx.Provider value={setScene}>
      <div className="flex min-h-dvh flex-col bg-paper text-ink">
        <Header />
        <div className="relative flex flex-1 flex-col md:min-h-[760px] md:block">
          <div className="relative h-[350px] md:absolute md:inset-0 md:h-auto">
            {map.data && <CountryMap country={country} airports={map.data.airports} scene={scene} month={map.data.month} padding={padding} />}
            <CountrySwitch className="absolute top-3 left-1/2 z-10 -translate-x-1/2 shadow-md md:left-auto md:right-4 md:translate-x-0 lg:hidden" />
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
