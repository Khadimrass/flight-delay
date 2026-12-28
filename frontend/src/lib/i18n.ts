import { createContext, useContext } from "react";
import type { Lang } from "./api";
import type { Country } from "./country";

export const FR = {
  "doc.title": "Ponctuel : ce vol sera-t-il en retard\u00a0?",
  "doc.description": "Ponctuel estime le risque de retard d'un vol à partir de 14 millions de vols américains, et explique pourquoi.",
  "nav.map": "Carte",
  "nav.predict": "Prédire",
  "nav.model": "Le modèle",
  "nav.main": "Navigation principale",
  "nav.lang": "Langue",
  "nav.dark": "Passer en mode sombre",
  "nav.light": "Passer en mode clair",
  "nav.github": "Code source sur GitHub",
  "nav.country": "Pays",
  "country.us": "États-Unis",
  "country.br": "Brésil",

  "home.kicker": "Prédiction des retards de vols",
  "home.title": "Ce vol sera-t-il en retard\u00a0?",
  "home.lede": "Un modèle entraîné sur 14 millions de vols américains estime le risque, des semaines avant le départ, et explique pourquoi.",
  "home.lateShare": "des vols en retard en {month}",
  "home.worst": "grand aéroport le plus en retard, {v}",
  "home.best": "le plus ponctuel, {v}",

  "form.from": "De",
  "form.to": "Vers",
  "form.swap": "Inverser départ et arrivée",
  "form.date": "Date",
  "form.time": "Heure",
  "form.carrier": "Compagnie",
  "form.submit": "Estimer le risque",
  "form.placeholder": "Ville ou code",
  "form.noMatch": "Aucun aéroport trouvé",
  "form.pickAirport": "Choisis un aéroport dans la liste.",
  "form.sameAirport": "Le départ et l'arrivée doivent être différents.",

  "legend.title": "Vols arrivés en retard, {month}",
  "legend.size": "Taille du cercle : nombre de vols au départ.",
  "map.label": "Carte des aéroports américains colorés selon leur taux de retard",
  "tooltip.share": "des {n} vols de {month} en retard",
  "tooltip.open": "Voir l'aéroport",

  "airport.back": "Toute la carte",
  "airport.share": "des {n} départs en retard en {month}, pour {base} sur tout le pays",
  "airport.byHour": "Selon l'heure de départ",
  "airport.worst": "Pire créneau : {h}, {v} de retards. Meilleur : {bh}, {bv}.",
  "airport.dests": "Destinations les plus fréquentes",
  "airport.predict": "Prédire un vol depuis {code}",
  "airport.notFound": "Cet aéroport n'est pas dans les données du mois de test.",

  "pred.back": "Modifier la recherche",
  "pred.subtitle": "{carrier} · {date} · départ {dep}, arrivée {arr}",
  "level.low": "Risque faible",
  "level.medium": "Risque moyen",
  "level.high": "Risque élevé",
  "pred.ratio": "Environ {strong} comme celui-ci arrive avec 15 minutes de retard ou plus. Moyenne du pays : {base}.",
  "pred.ratioStrong": "1 vol sur {n}",
  "pred.why": "Pourquoi ce risque",
  "pred.decrease": "diminue le risque",
  "pred.increase": "augmente le risque",
  "pred.hours": "Et à une autre heure\u00a0?",
  "pred.best": "En partant à {h}, le risque tombe à {v} sur cette route.",
  "pred.bestIsNow": "C'est déjà l'une des heures les moins risquées pour cette route.",
  "pred.pickHour": "Choisis une heure sur la courbe pour recalculer.",
  "pred.average": "moyenne {v}",
  "pred.note": "Le trafic à l'aéroport et la journée de l'avion prennent leurs valeurs habituelles pour ce jour et cette heure.",
  "pred.notOperated": "{carrier} n'a pas opéré cette route ces derniers mois : l'estimation reste théorique.",
  "pred.missing": "Choisis un départ, une arrivée, une date et une heure.",
  "pred.loading": "Calcul du risque…",
  "pred.invalid": "La date ou l'heure de cette adresse est illisible. Modifie la recherche.",
  "pred.hourAria": "Départ à {h} : risque {v}",

  "model.kicker": "Le modèle",
  "model.title": "Comment Ponctuel estime un retard",
  "model.intro":
    "Une bonne partie des retards vient de la météo et d'incidents du jour même : personne ne peut les prévoir des semaines à l'avance. Le modèle classe les vols du plus sûr au plus risqué, et dit dans quelle mesure.",
  "model.kpi.auc": "AUC du modèle, contre {b} pour une règle simple (compagnie × heure)",
  "model.kpi.base": "des vols du mois de test arrivés en retard",
  "model.kpi.top": "en retard parmi les 10 % de vols jugés les plus risqués",
  "model.kpi.rows": "vols de {month}, jamais vus pendant l'entraînement",
  "model.steps": "De la donnée brute à la carte",
  "model.step1.t": "Données",
  "model.step1.d": "25 mois de vols publiés par le ministère américain des Transports, 14 millions de lignes.",
  "model.step2.t": "Variables",
  "model.step2.d": "Seulement ce qui est connu à l'avance : horaires, aéroports, trafic prévu, journée de l'avion, jours fériés.",
  "model.step3.t": "LightGBM",
  "model.step3.d": "Arbres de décision boostés, découpage dans le temps : entraînement, mois de réglage, mois de test.",
  "model.step4.t": "Calibration",
  "model.step4.d": "Régression isotonique : un risque annoncé de 30 % correspond à environ 30 % de retards réels.",
  "model.step5.t": "En ligne",
  "model.step5.d": "Réentraîné chaque mois par GitHub Actions, servi par une API FastAPI et ce site React.",
  "model.rel.title": "Les probabilités sont-elles justes\u00a0?",
  "model.rel.sub": "Les vols de {month} rangés en 10 groupes, du moins risqué au plus risqué.",
  "model.rel.pred": "risque annoncé",
  "model.rel.obs": "retards réels",
  "model.rel.aria": "Risque annoncé et taux de retard réel par groupe de vols",
  "model.rel.low": "Le classement tient bien. Sur ce mois, les probabilités sont un peu basses : le niveau général des retards varie d'un mois à l'autre.",
  "model.rel.high": "Le classement tient bien. Sur ce mois, les probabilités sont un peu hautes : le niveau général des retards varie d'un mois à l'autre.",
  "model.rel.fair": "Le classement tient bien, et sur ce mois les probabilités sont proches des retards réels.",
  "model.imp.title": "Ce qui compte le plus",
  "model.imp.sub": "Part du gain apportée par chaque variable.",
  "model.causes.title": "Causes déclarées par les compagnies",
  "model.causes.sub": "Minutes de retard en {month}, par cause.",
  "model.noCauses.title": "Ce que les données ne disent pas",
  "model.noCauses.d":
    "L'ANAC ne publie ni l'avion utilisé ni la cause des retards. Le modèle ne sait donc pas si un avion enchaîne plusieurs vols dans la journée, ce qu'il utilise pour les États-Unis.",
  "model.limits.title": "Limites",
  "model.limits.1": "Vols intérieurs uniquement. Chaque pays a son propre modèle, entraîné sur ses propres vols.",
  "model.limits.2": "Pas de météo ni de retard du vol précédent : la prédiction vaut des semaines à l'avance, pas au dernier moment.",
  "model.limits.3": "Une AUC de {auc} classe bien les vols, mais ne dit jamais avec certitude lequel sera en retard.",
  "model.code": "Lire le code et la méthode",
  "model.credit": "Données : Bureau of Transportation Statistics (ministère américain des Transports). Aéroports : OpenFlights.",

  "error.generic": "Le serveur ne répond pas. Réessaie dans un instant.",
  "error.retry": "Réessayer",
  "loading": "Chargement…",
  "notFound.title": "Page introuvable",
  "notFound.back": "Revenir à la carte",
};

export type Key = keyof typeof FR;

const en: Record<Key, string> = {
  "doc.title": "Ponctuel: will this flight be late?",
  "doc.description": "Ponctuel estimates the risk of a flight delay from 14 million U.S. flights, and explains why.",
  "nav.map": "Map",
  "nav.predict": "Predict",
  "nav.model": "The model",
  "nav.main": "Main navigation",
  "nav.lang": "Language",
  "nav.dark": "Switch to dark mode",
  "nav.light": "Switch to light mode",
  "nav.github": "Source code on GitHub",
  "nav.country": "Country",
  "country.us": "United States",
  "country.br": "Brazil",

  "home.kicker": "Flight delay prediction",
  "home.title": "Will this flight be late?",
  "home.lede": "A model trained on 14 million U.S. flights estimates the risk weeks before departure, and explains why.",
  "home.lateShare": "of flights late in {month}",
  "home.worst": "most delayed major airport, {v}",
  "home.best": "most punctual, {v}",

  "form.from": "From",
  "form.to": "To",
  "form.swap": "Swap departure and arrival",
  "form.date": "Date",
  "form.time": "Time",
  "form.carrier": "Airline",
  "form.submit": "Estimate the risk",
  "form.placeholder": "City or code",
  "form.noMatch": "No airport found",
  "form.pickAirport": "Pick an airport from the list.",
  "form.sameAirport": "Departure and arrival must be different.",

  "legend.title": "Flights arriving late, {month}",
  "legend.size": "Circle size: number of departures.",
  "map.label": "Map of U.S. airports colored by delay rate",
  "tooltip.share": "of {n} flights in {month} were late",
  "tooltip.open": "Open airport",

  "airport.back": "Whole map",
  "airport.share": "of {n} departures late in {month}, vs {base} nationwide",
  "airport.byHour": "By departure time",
  "airport.worst": "Worst slot: {h}, {v} late. Best: {bh}, {bv}.",
  "airport.dests": "Most frequent destinations",
  "airport.predict": "Predict a flight from {code}",
  "airport.notFound": "This airport is not in the test month's data.",

  "pred.back": "Edit search",
  "pred.subtitle": "{carrier} · {date} · departs {dep}, arrives {arr}",
  "level.low": "Low risk",
  "level.medium": "Medium risk",
  "level.high": "High risk",
  "pred.ratio": "About {strong} like this one arrives 15 minutes late or more. National average: {base}.",
  "pred.ratioStrong": "1 flight in {n}",
  "pred.why": "Why this risk",
  "pred.decrease": "lowers the risk",
  "pred.increase": "raises the risk",
  "pred.hours": "What about another time?",
  "pred.best": "Leaving at {h}, the risk drops to {v} on this route.",
  "pred.bestIsNow": "This is already one of the safest times for this route.",
  "pred.pickHour": "Pick a time on the curve to recompute.",
  "pred.average": "average {v}",
  "pred.note": "Airport traffic and the aircraft's day use their usual values for this day and time.",
  "pred.notOperated": "{carrier} has not flown this route in recent months: the estimate is theoretical.",
  "pred.missing": "Choose a departure, an arrival, a date and a time.",
  "pred.loading": "Computing the risk…",
  "pred.invalid": "The date or time in this address cannot be read. Edit the search.",
  "pred.hourAria": "Departure at {h}: risk {v}",

  "model.kicker": "The model",
  "model.title": "How Ponctuel estimates a delay",
  "model.intro":
    "Much of the delay comes from weather and same-day incidents: nobody can predict those weeks ahead. The model ranks flights from safest to riskiest, and says by how much.",
  "model.kpi.auc": "Model AUC, vs {b} for a simple rule (airline × hour)",
  "model.kpi.base": "of test-month flights arrived late",
  "model.kpi.top": "late among the 10% of flights rated riskiest",
  "model.kpi.rows": "flights from {month}, never seen during training",
  "model.steps": "From raw data to the map",
  "model.step1.t": "Data",
  "model.step1.d": "25 months of flights published by the U.S. Department of Transportation, 14 million rows.",
  "model.step2.t": "Features",
  "model.step2.d": "Only what is known in advance: schedules, airports, planned traffic, the aircraft's day, public holidays.",
  "model.step3.t": "LightGBM",
  "model.step3.d": "Gradient-boosted trees with a time-based split: training, tuning month, test month.",
  "model.step4.t": "Calibration",
  "model.step4.d": "Isotonic regression: a 30% risk matches roughly 30% of flights actually late.",
  "model.step5.t": "Online",
  "model.step5.d": "Retrained monthly by GitHub Actions, served by a FastAPI API and this React site.",
  "model.rel.title": "Are the probabilities right?",
  "model.rel.sub": "Flights from {month} sorted into 10 groups, from least to most risky.",
  "model.rel.pred": "predicted risk",
  "model.rel.obs": "actual delays",
  "model.rel.aria": "Predicted risk and actual delay rate per group of flights",
  "model.rel.low": "The ranking holds well. This month the probabilities run a little low: the overall delay level varies from month to month.",
  "model.rel.high": "The ranking holds well. This month the probabilities run a little high: the overall delay level varies from month to month.",
  "model.rel.fair": "The ranking holds well, and this month the probabilities are close to the actual delays.",
  "model.imp.title": "What matters most",
  "model.imp.sub": "Share of the gain brought by each feature.",
  "model.causes.title": "Causes reported by airlines",
  "model.causes.sub": "Minutes of delay in {month}, by cause.",
  "model.noCauses.title": "What the data does not say",
  "model.noCauses.d":
    "ANAC publishes neither the aircraft used nor the cause of delays. So the model cannot tell whether a plane flies several legs that day, which it does use for the United States.",
  "model.limits.title": "Limits",
  "model.limits.1": "Domestic flights only. Each country has its own model, trained on its own flights.",
  "model.limits.2": "No weather and no previous-leg delay: predictions hold weeks ahead, not at the last minute.",
  "model.limits.3": "An AUC of {auc} ranks flights well, but never says for sure which one will be late.",
  "model.code": "Read the code and the method",
  "model.credit": "Data: Bureau of Transportation Statistics (U.S. Department of Transportation). Airports: OpenFlights.",

  "error.generic": "The server is not responding. Try again in a moment.",
  "error.retry": "Try again",
  loading: "Loading…",
  "notFound.title": "Page not found",
  "notFound.back": "Back to the map",
};

/** Noms renvoyés par l'API en français (causes) et noms internes des variables. */
const extra = {
  fr: {
    features: {
      dep_min: "Heure de départ", origin: "Aéroport de départ", dest: "Aéroport d'arrivée", month: "Mois", carrier: "Compagnie",
      arr_hour: "Heure d'arrivée", holiday_days: "Jours fériés proches", dow: "Jour de la semaine", tail_leg: "Rang du vol dans la journée de l'avion",
      origin_hour_deps: "Trafic au départ dans l'heure", dep_hour: "Heure de départ (heure)", distance: "Distance", crs_elapsed: "Durée prévue",
      dest_hour_arrs: "Trafic à l'arrivée", origin_day_deps: "Trafic du jour", tail_legs_day: "Vols de l'avion dans la journée",
    },
    causes: {} as Record<string, string>,
  },
  en: {
    features: {
      dep_min: "Departure time", origin: "Departure airport", dest: "Arrival airport", month: "Month", carrier: "Airline",
      arr_hour: "Arrival time", holiday_days: "Nearby holidays", dow: "Day of week", tail_leg: "Flight's rank in the aircraft's day",
      origin_hour_deps: "Departure traffic that hour", dep_hour: "Departure hour", distance: "Distance", crs_elapsed: "Scheduled duration",
      dest_hour_arrs: "Arrival traffic", origin_day_deps: "Daily traffic", tail_legs_day: "Aircraft's flights that day",
    },
    causes: {
      "Avion arrivé en retard": "Late-arriving aircraft",
      Compagnie: "Airline",
      "Contrôle aérien et trafic": "Air traffic control and volume",
      "Météo extrême": "Extreme weather",
      Sûreté: "Security",
    } as Record<string, string>,
  },
};

/** Textes propres à un pays ; tous les autres sont communs. */
const byCountry: Record<Country, Record<Lang, Partial<Record<Key, string>>>> = {
  us: { fr: {}, en: {} },
  br: {
    fr: {
      "doc.description": "Ponctuel estime le risque de retard d'un vol à partir de deux ans de vols brésiliens, et explique pourquoi.",
      "home.lede": "Un modèle entraîné sur deux ans de vols brésiliens estime le risque, des semaines avant le départ, et explique pourquoi.",
      "map.label": "Carte des aéroports brésiliens colorés selon leur taux de retard",
      "pred.note": "Le trafic à l'aéroport prend sa valeur habituelle pour ce jour et cette heure. Les heures sont locales.",
      "model.step1.d": "25 mois de vols publiés par l'ANAC, l'aviation civile brésilienne : environ 1,6 million de lignes.",
      "model.step2.d": "Seulement ce qui est connu à l'avance : horaires, aéroports, trafic prévu, jours fériés brésiliens.",
      "model.step3.d": "Arbres de décision boostés, découpage dans le temps : entraînement, six mois de réglage, mois de test.",
      "model.credit": "Données : ANAC, Voo Regular Ativo (aviation civile brésilienne). Aéroports : airportsdata. Carte : Natural Earth.",
    },
    en: {
      "doc.description": "Ponctuel estimates the risk of a flight delay from two years of Brazilian flights, and explains why.",
      "home.lede": "A model trained on two years of Brazilian flights estimates the risk weeks before departure, and explains why.",
      "map.label": "Map of Brazilian airports colored by delay rate",
      "pred.note": "Airport traffic uses its usual value for this day and time. Times are local.",
      "model.step1.d": "25 months of flights published by ANAC, Brazil's civil aviation agency: about 1.6 million rows.",
      "model.step2.d": "Only what is known in advance: schedules, airports, planned traffic, Brazilian public holidays.",
      "model.step3.d": "Gradient-boosted trees with a time-based split: training, six tuning months, test month.",
      "model.credit": "Data: ANAC, Voo Regular Ativo (Brazilian civil aviation agency). Airports: airportsdata. Map: Natural Earth.",
    },
  },
};

const dicts: Record<Lang, Record<Key, string>> = { fr: FR, en };

export type Vars = Record<string, string | number>;

export function translate(lang: Lang, key: Key, vars?: Vars, country: Country = "us"): string {
  let s = byCountry[country][lang][key] ?? dicts[lang][key] ?? FR[key];
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, String(v));
  if (lang === "fr") s = s.replace(/\bde (?=avril|août|octobre)/g, "d'"); // « vols d'octobre »
  return s;
}

export interface I18n {
  lang: Lang;
  setLang: (l: Lang) => void;
  /** Pays affiché, lu dans l'adresse */
  country: Country;
  t: (key: Key, vars?: Vars) => string;
  feature: (name: string) => string;
  cause: (name: string) => string;
}

export const I18nCtx = createContext<I18n | null>(null);
export const LANG_STORAGE = "ponctuel-lang";

const valid = (x: string | null): Lang | null => (x === "fr" || x === "en" ? x : null);

/** D'abord l'adresse (?lang=en, pour un lien envoyé), puis le choix gardé, puis la langue du navigateur. */
export const guessLang = (search: string, saved: string | null, browser: string): Lang =>
  valid(new URLSearchParams(search).get("lang")) ?? valid(saved) ?? (/^fr\b/i.test(browser) ? "fr" : "en");

/** Un clic sur FR ou EN l'emporte sur la langue du lien : sans cela, elle reviendrait au rechargement. */
export function forgetLangInUrl() {
  const url = new URL(window.location.href);
  if (!url.searchParams.has("lang")) return;
  url.searchParams.delete("lang");
  window.history.replaceState(window.history.state, "", url);
}

export function makeI18n(lang: Lang, setLang: (l: Lang) => void, country: Country): I18n {
  return {
    lang,
    setLang,
    country,
    t: (key, vars) => translate(lang, key, vars, country),
    feature: (name) => (extra[lang].features as Record<string, string>)[name] ?? name,
    cause: (name) => extra[lang].causes[name] ?? name,
  };
}

export function useI18n(): I18n {
  const ctx = useContext(I18nCtx);
  if (!ctx) throw new Error("useI18n hors de I18nProvider");
  return ctx;
}
