import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import type { Prediction } from "../lib/api";
import { I18nProvider } from "../lib/I18nProvider";
import { PredictionPage } from "./PredictionPage";

const prediction = (time: string, risk: number): Prediction => ({
  flight: { date: "2027-01-02", carrier: "UA", carrier_name: "United Airlines", origin: "ORD", origin_city: "Chicago, IL", dest: "LGA", dest_city: "New York, NY", dep: time, arr: "20:50" },
  risk,
  base_rate: 0.229,
  factors: [
    { key: "origin_traffic", label: "Trafic au départ", value: "58 départs prévus dans l'heure", effect: 0.25 },
    { key: "month", label: "Mois", value: "janvier", effect: -0.19 },
  ],
  carrier_on_route: 120,
  route_flights: 973,
  by_hour: Array.from({ length: 19 }, (_, i) => ({ hour: i + 5, risk: 0.09 + i * 0.012 })),
});

function setup() {
  const calls: { dep_time: string; lang: string }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/predict") {
        const body = JSON.parse(String(init?.body));
        calls.push(body);
        return new Response(JSON.stringify(prediction(body.dep_time, body.dep_time === "06:00" ? 0.105 : 0.28)), { status: 200 });
      }
      return new Response(JSON.stringify({ airports: [], routes: [], carriers: [] }), { status: 200 });
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider initial="fr">
        <MemoryRouter initialEntries={["/prediction?from=ORD&to=LGA&date=2027-01-02&time=18:30&carrier=UA"]}>
          <Routes>
            <Route path="/prediction" element={<PredictionPage />} />
          </Routes>
        </MemoryRouter>
      </I18nProvider>
    </QueryClientProvider>,
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

it("affiche le risque, son niveau et ses raisons", async () => {
  const calls = setup();
  expect(await screen.findByRole("heading", { name: "ORD → LGA" })).toBeInTheDocument();
  expect((await screen.findAllByRole("img", { name: "28 %" }))[0]).toBeInTheDocument();
  expect(screen.getByText("Risque moyen")).toBeInTheDocument();
  expect(screen.getByText("Trafic au départ")).toBeInTheDocument();
  expect(calls[0]).toMatchObject({ origin: "ORD", dest: "LGA", dep_time: "18:30", lang: "fr" });
});

it("recalcule quand on choisit une autre heure sur la courbe", async () => {
  const user = userEvent.setup();
  const calls = setup();
  await screen.findByRole("heading", { name: "ORD → LGA" });
  const six = (await screen.findAllByRole("button", { name: /Départ à 6 h/ }))[0];
  await user.click(six);
  expect(await screen.findAllByRole("img", { name: "11 %" })).not.toHaveLength(0);
  expect(calls.at(-1)).toMatchObject({ dep_time: "06:00" });
});
