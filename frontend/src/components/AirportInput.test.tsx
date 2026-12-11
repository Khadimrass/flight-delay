import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import type { MapAirport } from "../lib/api";
import { I18nProvider } from "../lib/I18nProvider";
import { AirportInput } from "./AirportInput";

const AIRPORTS: MapAirport[] = [
  { code: "ORD", city: "Chicago, IL", name: "Chicago O'Hare International Airport", lat: 0, lon: 0, flights: 31805, late: 0.31 },
  { code: "MDW", city: "Chicago, IL", name: "Chicago Midway International Airport", lat: 0, lon: 0, flights: 6000, late: 0.2 },
  { code: "BOS", city: "Boston, MA", name: "General Edward Lawrence Logan International Airport", lat: 0, lon: 0, flights: 11471, late: 0.3 },
];

function Harness() {
  const [code, setCode] = useState("BOS");
  return (
    <I18nProvider initial="fr">
      <AirportInput label="De" airports={AIRPORTS} value={code} onChange={setCode} />
      <output>{code}</output>
    </I18nProvider>
  );
}

it("se choisit au clavier", async () => {
  const user = userEvent.setup();
  render(<Harness />);
  const input = screen.getByRole("combobox", { name: "De" });
  expect(input).toHaveValue("BOS · Boston");
  await user.click(input);
  await user.keyboard("chic");
  expect(screen.getAllByRole("option")).toHaveLength(2);
  await user.keyboard("{ArrowDown}{Enter}");
  expect(document.querySelector("output")).toHaveTextContent("MDW");
  expect(input).toHaveValue("MDW · Chicago");
});

it("se ferme avec Échap sans changer la valeur", async () => {
  const user = userEvent.setup();
  render(<Harness />);
  const input = screen.getByRole("combobox", { name: "De" });
  await user.click(input);
  await user.keyboard("chic{Escape}");
  expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  expect(document.querySelector("output")).toHaveTextContent("BOS");
});
