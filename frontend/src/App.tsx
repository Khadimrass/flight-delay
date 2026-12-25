import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { MapShell } from "./components/MapShell";
import { ScrollToTop } from "./components/ScrollToTop";
import { AirportPage } from "./pages/AirportPage";
import { MapPage } from "./pages/MapPage";
import { NotFound } from "./pages/NotFound";
import { PredictionPage } from "./pages/PredictionPage";

// Page du modèle chargée à part : elle n'est pas utile sur la carte
const ModelPage = lazy(() => import("./pages/ModelPage").then((m) => ({ default: m.ModelPage })));

export default function App() {
  return (
    <>
      <ScrollToTop />
      <Routes>
        <Route element={<MapShell />}>
          <Route index element={<MapPage />} />
          <Route path="aeroport/:code" element={<AirportPage />} />
          <Route path="prediction" element={<PredictionPage />} />
        </Route>
        <Route
          path="modele"
          element={
            <Suspense fallback={null}>
              <ModelPage />
            </Suspense>
          }
        />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
