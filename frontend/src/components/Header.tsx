import { NavLink, Link } from "react-router-dom";
import { useI18n } from "../lib/i18n";
import { useTheme } from "../lib/theme";
import { inCountry } from "../lib/country";
import { CountrySwitch } from "./CountrySwitch";
import { Icon, SwapIcon } from "./Icon";

export function Header() {
  const { t, lang, setLang, country } = useI18n();
  const { dark, toggle } = useTheme();
  const links = [
    { to: inCountry(country, "/"), label: t("nav.map"), end: true },
    { to: inCountry(country, "/prediction"), label: t("nav.predict"), end: false },
    { to: inCountry(country, "/modele"), label: t("nav.model"), end: false },
  ];
  return (
    <header className="relative z-20 flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-high bg-card/90 px-4 py-3 backdrop-blur md:px-8">
      <Link to={inCountry(country, "/")} className="flex items-center gap-3 text-ink no-underline">
        <span className="flex size-9 -rotate-45 items-center justify-center rounded-[10px] bg-ink text-paper">
          <Icon name="plane" size={18} />
        </span>
        <span className="font-display text-[26px] font-bold tracking-tight">Ponctuel</span>
      </Link>
      <nav aria-label={t("nav.main")} className="order-3 flex w-full gap-1 md:order-none md:ml-3 md:w-auto">
        {links.map((l) => (
          <NavLink
            key={l.to}
            to={l.to}
            end={l.end}
            className={({ isActive }) =>
              `rounded-full px-4 py-3 text-[15px] font-semibold no-underline transition-colors ${
                isActive ? "bg-ink text-paper" : "text-ink hover:bg-line/60"
              }`
            }
          >
            {l.label}
          </NavLink>
        ))}
      </nav>
      <div className="ml-auto flex items-center gap-2">
        <CountrySwitch className="hidden lg:block" />
        <div role="group" aria-label={t("nav.lang")} className="flex rounded-full border border-line bg-paper p-1">
          {(["fr", "en"] as const).map((l) => (
            <button
              key={l}
              type="button"
              lang={l}
              aria-label={l === "fr" ? "Français" : "English"}
              aria-pressed={lang === l}
              onClick={() => setLang(l)}
              className={`min-h-10 rounded-full px-3 text-[13px] font-bold uppercase ${
                lang === l ? "bg-card text-ink shadow-sm" : "text-soft"
              }`}
            >
              {l}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={toggle}
          aria-label={dark ? t("nav.light") : t("nav.dark")}
          className="flex size-11 items-center justify-center rounded-full border border-line bg-card text-ink"
        >
          <SwapIcon from="sun" to="moon" on={dark} />
        </button>
        <a
          href="https://github.com/Khadimrass/flight-delay"
          aria-label={t("nav.github")}
          className="flex size-11 items-center justify-center rounded-full border border-line bg-card text-ink"
        >
          <Icon name="github" />
        </a>
      </div>
    </header>
  );
}
