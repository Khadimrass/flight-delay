/** Pays couverts : chacun a son modèle, ses aéroports et sa carte. L'adresse dit lequel on regarde (« /br/… »). */
export type Country = "us" | "br";

export const COUNTRIES: Country[] = ["us", "br"];

export const countryFromPath = (pathname: string): Country => (/^\/br(\/|$)/.test(pathname) ? "br" : "us");

/** L'adresse d'une page dans un pays : ("br", "/modele") → « /br/modele ». */
export const inCountry = (country: Country, path: string): string => (country === "us" ? path : `/${country}${path === "/" ? "" : path}`);

/** La même page dans un autre pays. Un aéroport ou un vol n'existe que chez lui : on revient à la carte ou au formulaire. */
export function samePage(pathname: string, to: Country): string {
  const page = pathname.replace(/^\/br(?=\/|$)/, "") || "/";
  return inCountry(to, page === "/modele" || page === "/prediction" ? page : "/");
}
