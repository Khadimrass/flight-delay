import { useLocation } from "react-router-dom";
import App from "./App";
import { countryFromPath } from "./lib/country";
import { I18nProvider } from "./lib/I18nProvider";

/** Les textes dépendent du pays, et le pays se lit dans l'adresse. */
export function Site() {
  const { pathname } = useLocation();
  return (
    <I18nProvider country={countryFromPath(pathname)}>
      <App />
    </I18nProvider>
  );
}
