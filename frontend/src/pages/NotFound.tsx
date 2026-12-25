import { Link } from "react-router-dom";
import { Header } from "../components/Header";
import { inCountry } from "../lib/country";
import { useI18n } from "../lib/i18n";

export function NotFound() {
  const { t, country } = useI18n();
  return (
    <div className="min-h-dvh bg-paper text-ink">
      <Header />
      <main className="mx-auto max-w-xl px-6 py-24 text-center">
        <h1 className="font-display text-5xl font-bold">{t("notFound.title")}</h1>
        <Link to={inCountry(country, "/")} className="mt-6 inline-flex min-h-11 items-center font-bold text-accent">
          {t("notFound.back")}
        </Link>
      </main>
    </div>
  );
}
