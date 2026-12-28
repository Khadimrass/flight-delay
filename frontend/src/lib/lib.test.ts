import { matchAirports } from "./airports";
import type { MapAirport } from "./api";
import { countryFromPath, samePage } from "./country";
import { labelled, num, pct } from "./format";
import { forgetLangInUrl, FR, guessLang, type Key, translate } from "./i18n";
import { calibration, oneIn, riskColor, riskLevel } from "./risk";

const ap = (code: string, city: string, name: string, flights: number): MapAirport => ({ code, city, name, flights, lat: 0, lon: 0, late: 0.2 });
const AIRPORTS = [
  ap("ORD", "Chicago, IL", "Chicago O'Hare International Airport", 31805),
  ap("MDW", "Chicago, IL", "Chicago Midway International Airport", 6000),
  ap("LGA", "New York, NY", "La Guardia Airport", 10483),
  ap("SJU", "San Juan, PR", "Luis Munoz Marin International Airport", 2000),
  ap("SJC", "San Jose, CA", "Norman Y. Mineta San José International Airport", 3000),
];

describe("échelle du risque", () => {
  it("va du vert d'eau au magenta", () => {
    expect(riskColor(0.05)).toBe("#0e9f8e");
    expect(riskColor(0.25)).toBe("#e19a2e");
    expect(riskColor(0.6)).toBe("#c8326b");
    expect(riskColor(0.2)).not.toBe(riskColor(0.3));
  });

  it("compare le risque à la moyenne", () => {
    expect(riskLevel(0.4, 0.23)).toBe("high");
    expect(riskLevel(0.28, 0.23)).toBe("medium");
    expect(riskLevel(0.1, 0.23)).toBe("low");
  });

  it("exprime le risque en « 1 vol sur n »", () => {
    expect(oneIn(0.28)).toBe(4);
    expect(oneIn(0.5)).toBe(2);
    expect(oneIn(0)).toBe(100);
  });
});

describe("recherche d'aéroport", () => {
  it("met le code exact en premier", () => {
    expect(matchAirports(AIRPORTS, "lga")[0].code).toBe("LGA");
  });

  it("trouve par ville, les plus fréquentés d'abord", () => {
    expect(matchAirports(AIRPORTS, "chic").map((a) => a.code)).toEqual(["ORD", "MDW"]);
  });

  it("ignore les accents", () => {
    expect(matchAirports(AIRPORTS, "san jose").map((a) => a.code)).toEqual(["SJC"]);
    expect(matchAirports(AIRPORTS, "José").map((a) => a.code)).toEqual(["SJC"]);
  });

  it("propose les plus grands aéroports quand le champ est vide", () => {
    expect(matchAirports(AIRPORTS, "", 2)).toHaveLength(2);
  });
});

describe("formats et traductions", () => {
  it("écrit les pourcentages à la française ou à l'anglaise, sans coupure", () => {
    expect(pct(0.229, "fr", 1)).toBe("22,9 %");
    expect(pct(0.229, "en", 1)).toBe("22.9%");
    expect(num(31805, "fr")).toBe("31 805");
  });

  it("remplit les variables", () => {
    expect(translate("fr", "airport.predict", { code: "ORD" })).toBe("Prédire un vol depuis ORD");
    expect(translate("fr", "model.kpi.rows", { month: "octobre 2026" })).toContain("vols d'octobre 2026");
    expect(translate("fr", "model.kpi.rows", { month: "mai 2026" })).toContain("vols de mai 2026");
    expect(translate("en", "airport.predict", { code: "ORD" })).toBe("Predict a flight from ORD");
  });
});

it("dit si les probabilités sont basses, hautes ou justes", () => {
  const row = (predicted: number, observed: number) => [{ predicted, observed, n: 100 }];
  expect(calibration(row(0.2, 0.24))).toBe("low"); // septembre 2026
  expect(calibration(row(0.24, 0.2))).toBe("high"); // octobre 2026
  expect(calibration(row(0.2, 0.205))).toBe("fair");
});

describe("pays", () => {
  it("lit le pays dans l'adresse", () => {
    expect(countryFromPath("/")).toBe("us");
    expect(countryFromPath("/br")).toBe("br");
    expect(countryFromPath("/br/aeroport/GRU")).toBe("br");
    expect(countryFromPath("/bravo")).toBe("us");
  });

  it("change de pays en gardant la page quand elle existe ailleurs", () => {
    expect(samePage("/modele", "br")).toBe("/br/modele");
    expect(samePage("/br/modele", "us")).toBe("/modele");
    expect(samePage("/br/aeroport/GRU", "us")).toBe("/");
    expect(samePage("/", "br")).toBe("/br");
  });

  it("adapte les textes au pays, et garde les textes communs", () => {
    expect(translate("fr", "home.lede", undefined, "br")).toContain("vols brésiliens");
    expect(translate("fr", "home.lede")).toContain("vols américains");
    expect(translate("en", "form.submit", undefined, "br")).toBe("Estimate the risk");
  });
});

describe("langue", () => {
  it("suit l'adresse, puis le choix gardé, puis le navigateur", () => {
    expect(guessLang("?lang=en", "fr", "fr-FR")).toBe("en");
    expect(guessLang("?from=ORD&lang=fr", null, "en-US")).toBe("fr");
    expect(guessLang("?lang=tr", "fr", "en-US")).toBe("fr");
    expect(guessLang("", null, "fr")).toBe("fr");
    expect(guessLang("", null, "tr-TR")).toBe("en");
  });

  it("oublie la langue du lien après un clic, sans perdre le reste de l'adresse", () => {
    window.history.replaceState(null, "", "/prediction?from=ORD&lang=en&to=LGA");
    forgetLangInUrl();
    expect(window.location.search).toBe("?from=ORD&to=LGA");
    window.history.replaceState(null, "", "/");
  });

  it("n'a aucun texte français du côté anglais", () => {
    const french = /[éèêàùçœ]| [:;?!%]|\b(le|la|les|des|du|une|pour|dans|vols?|retards?)\b/i;
    for (const country of ["us", "br"] as const) {
      const left = (Object.keys(FR) as Key[]).map((k) => translate("en", k, undefined, country)).filter((s) => french.test(s));
      expect(left).toEqual([]);
    }
    expect(labelled("ORD", "22%", "en")).toBe("ORD: 22%");
  });
});
