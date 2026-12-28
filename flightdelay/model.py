"""Chargement des artefacts et prédiction, utilisés par l'API.

Deux façons de prédire :
- un vol réel du mois de test (toutes les variables sont connues, et on peut comparer avec ce qui s'est passé) ;
- un vol imaginé (« et si ») : compagnie, route, date et heure ; le trafic et la journée de l'avion prennent
  leurs valeurs habituelles.
"""

from __future__ import annotations

import ctypes
import gc
import json
from dataclasses import dataclass
from datetime import date as Date
from functools import lru_cache
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .features import FEATURES, clock_shift, holiday_distance, to_matrix

CARRIER_NAMES = {
    "9E": "Endeavor Air", "AA": "American Airlines", "AS": "Alaska Airlines", "B6": "JetBlue", "C5": "CommuteAir",
    "DL": "Delta Air Lines", "EV": "ExpressJet", "F9": "Frontier", "G4": "Allegiant", "G7": "GoJet",
    "HA": "Hawaiian Airlines", "MQ": "Envoy Air", "NK": "Spirit", "OH": "PSA Airlines", "OO": "SkyWest",
    "PT": "Piedmont", "QX": "Horizon Air", "UA": "United Airlines", "WN": "Southwest", "YX": "Republic Airways",
    "ZW": "Air Wisconsin",
    # Brésil : codes OACI (trois lettres)
    "ABJ": "Abaeté", "ACN": "Azul Conecta", "AZU": "Azul", "GLO": "GOL", "PAM": "MAP", "PTB": "Voepass",
    "SID": "Sideral", "TAM": "LATAM", "TTL": "Total",
}  # fmt: skip

# Coordonnées et noms des aéroports, par pays
AIRPORTS = {"us": "airports.csv", "br": "airports_br.csv"}

DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]  # fmt: skip
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]  # fmt: skip

# Variables regroupées en un seul facteur lisible dans l'explication
GROUPS = {
    "dep_hour": "time", "dep_min": "time", "arr_hour": "arr_time",
    "origin_hour_deps": "origin_traffic", "origin_day_deps": "origin_traffic",
    "tail_leg": "aircraft_day", "tail_legs_day": "aircraft_day",
    "distance": "length", "crs_elapsed": "length",
}  # fmt: skip


class UnknownRoute(ValueError):
    """Route, aéroport ou compagnie absents des données. Le message existe dans les deux langues du site."""

    def __init__(self, fr: str, en: str):
        super().__init__(fr)
        self.en = en

    def message(self, lang: str) -> str:
        return self.en if lang == "en" else str(self)


@dataclass
class Factor:
    key: str
    label: str
    value: str
    effect: float  # contribution au score du modèle (échelle log-odds) : > 0 augmente le risque


class Predictor:
    def __init__(self, folder: Path):
        folder = Path(folder)
        self.booster = lgb.Booster(model_file=str(folder / "model.txt"))
        cal = json.loads((folder / "calibration.json").read_text())
        self.cal_x, self.cal_y = np.array(cal["x"]), np.array(cal["y"])
        self.meta = json.loads((folder / "meta.json").read_text())
        self.country = self.meta.get("country", "us")
        days = self.meta.get("holidays")
        self.holidays = None if days is None else pd.DatetimeIndex(pd.to_datetime(days))
        self.holiday_days = lru_cache(maxsize=512)(self._holiday_days)
        self.metrics = json.loads((folder / "metrics.json").read_text())
        self.stats = json.loads((folder / "stats.json").read_text())
        self.flights = load_flights(folder / "flights.parquet")
        self.lookups = {p.stem: pd.read_parquet(p) for p in (folder / "lookups").glob("*.parquet")}
        if "shift" not in self.lookups["route"]:  # modèle publié avant l'ajout de cette colonne
            route = ["origin", "dest"]
            known = self.flights[route].astype(str).assign(shift=clock_shift(self.flights))
            shift = known.groupby(route)["shift"].median().reset_index()
            typed = self.lookups["route"].astype({c: str for c in route})
            self.lookups["route"] = typed.merge(shift, how="left", on=route).fillna({"shift": 0.0})
        self.categories = self.meta["categories"]
        self.cities = dict(zip(self.lookups["airports"]["code"], self.lookups["airports"]["city"], strict=True))
        self._build_geo()
        keys = {"origin_hour": ["origin", "dow", "dep_hour"], "dest_hour": ["dest", "dow", "arr_hour"],
                "origin_day": ["origin", "dow"], "carrier_leg": ["carrier", "dep_hour"]}  # fmt: skip
        self._typical = {}
        for table, cols in keys.items():
            t = self.lookups[table]
            key_cols = [
                t[c].astype(str)
                if t[c].dtype == object or str(t[c].dtype) in ("string", "category")
                else t[c].astype(int)
                for c in cols
            ]
            keys_list = list(zip(*(k.tolist() for k in key_cols), strict=True))
            self._typical[table] = {
                (*k, c): v for c in t.columns if c not in cols for k, v in zip(keys_list, t[c].tolist(), strict=True)
            }
        for table in ("origin_hour", "dest_hour", "origin_day", "carrier_leg"):
            del self.lookups[table]  # déjà rangées dans _typical
        free_memory()

    # ---------- calcul ----------

    def calibrate(self, raw: np.ndarray) -> np.ndarray:
        return np.interp(raw, self.cal_x, self.cal_y)

    def score(self, rows: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        X = to_matrix(rows, self.categories)
        raw = self.booster.predict(X)
        contrib = self.booster.predict(X, pred_contrib=True)
        return self.calibrate(raw), contrib

    def explain(self, row: pd.Series, contrib: np.ndarray, top: int = 6, lang: str = "fr") -> list[Factor]:
        grouped: dict[str, float] = {}
        for feature, value in zip(FEATURES, contrib[: len(FEATURES)], strict=True):
            key = GROUPS.get(feature, feature)
            grouped[key] = grouped.get(key, 0.0) + float(value)
        describe = self._describe_en if lang == "en" else self._describe
        if pd.isna(row["tail_leg"]) and not grouped["aircraft_day"]:
            del grouped["aircraft_day"]  # pays sans immatriculations : la variable n'existe pas dans le modèle
        factors = [Factor(k, *describe(k, row), round(v, 3)) for k, v in grouped.items()]
        factors.sort(key=lambda f: -abs(f.effect))
        return factors[:top]

    def _describe(self, key: str, r: pd.Series) -> tuple[str, str]:
        if key == "time":
            return "Heure de départ", hm(r["dep_min"])
        if key == "arr_time":
            return "Heure d'arrivée", hm(r["arr_min"]) if "arr_min" in r and pd.notna(
                r["arr_min"]
            ) else f"{int(r['arr_hour'])} h"
        if key == "carrier":
            return "Compagnie", CARRIER_NAMES.get(str(r["carrier"]), str(r["carrier"]))
        if key in ("origin", "dest"):
            code = str(r[key])
            city = self.cities.get(code, "")
            return (
                "Aéroport de départ" if key == "origin" else "Aéroport d'arrivée"
            ), f"{code}{f' ({city})' if city else ''}"
        if key == "origin_traffic":
            return "Trafic au départ", f"{int(r['origin_hour_deps'])} départs prévus dans l'heure"
        if key == "dest_hour_arrs":
            return "Trafic à l'arrivée", f"{int(r['dest_hour_arrs'])} arrivées prévues dans l'heure"
        if key == "aircraft_day":
            if pd.isna(r["tail_leg"]):
                return "Journée de l'avion", "inconnue"
            return "Journée de l'avion", f"vol {int(r['tail_leg'])} sur {int(r['tail_legs_day'])} de la journée"
        if key == "length":
            return "Longueur du vol", f"{round(float(r['distance']) * 1.609):,} km".replace(",", " ")
        if key == "dow":
            return "Jour de la semaine", DAYS[int(r["dow"])]
        if key == "month":
            return "Mois", MONTHS[int(r["month"]) - 1]
        if key == "holiday_days":
            d = int(r["holiday_days"])
            return "Jours fériés", "loin d'un jour férié" if d >= 10 else (
                "jour férié" if d == 0 else f"à {d} jour{'s' if d > 1 else ''} d'un férié"
            )
        return key, str(r.get(key, ""))

    def _describe_en(self, key: str, r: pd.Series) -> tuple[str, str]:
        if key == "time":
            return "Departure time", hm(r["dep_min"])
        if key == "arr_time":
            return "Arrival time", hm(r["arr_min"]) if "arr_min" in r and pd.notna(
                r["arr_min"]
            ) else f"{int(r['arr_hour'])}:00"
        if key == "carrier":
            return "Airline", CARRIER_NAMES.get(str(r["carrier"]), str(r["carrier"]))
        if key in ("origin", "dest"):
            code = str(r[key])
            city = self.cities.get(code, "")
            return (
                "Departure airport" if key == "origin" else "Arrival airport"
            ), f"{code}{f' ({city})' if city else ''}"
        if key == "origin_traffic":
            return "Departure traffic", f"{int(r['origin_hour_deps'])} departures scheduled that hour"
        if key == "dest_hour_arrs":
            return "Arrival traffic", f"{int(r['dest_hour_arrs'])} arrivals scheduled that hour"
        if key == "aircraft_day":
            if pd.isna(r["tail_leg"]):
                return "Aircraft's day", "unknown"
            return "Aircraft's day", f"flight {int(r['tail_leg'])} of {int(r['tail_legs_day'])} that day"
        if key == "length":
            return "Flight length", f"{round(float(r['distance']) * 1.609):,} km"
        if key == "dow":
            return "Day of week", DAYS_EN[int(r["dow"])]
        if key == "month":
            return "Month", MONTHS_EN[int(r["month"]) - 1]
        if key == "holiday_days":
            d = int(r["holiday_days"])
            return "Public holidays", "far from a holiday" if d >= 10 else (
                "public holiday" if d == 0 else f"{d} day{'s' if d > 1 else ''} from a holiday"
            )
        return key, str(r.get(key, ""))

    # ---------- carte et aéroports ----------

    def _build_geo(self) -> None:
        coords = pd.read_csv(Path(__file__).with_name(AIRPORTS[self.country])).set_index("code")
        self.airport_names = coords["name"].to_dict()
        scored = self.flights[self.flights["late"].notna()]
        g = scored.groupby("origin", observed=True).agg(flights=("late", "size"), late=("late", "mean"))
        g = g.join(coords[["lat", "lon"]], how="inner").sort_values("flights", ascending=False)
        self.map_airports = [
            {"code": str(c), "city": self.cities.get(str(c), ""), "name": self.airport_names.get(c, ""), "lat": float(r.lat),
             "lon": float(r.lon), "flights": int(r.flights), "late": round(float(r.late), 4)}
            for c, r in g.iterrows()
        ]  # fmt: skip
        r = scored.groupby(["origin", "dest"], observed=True).agg(flights=("late", "size"), late=("late", "mean"))
        r = r.sort_values("flights", ascending=False).head(80)
        self.map_routes = [
            {"o": str(o), "d": str(d), "flights": int(x.flights), "late": round(float(x.late), 4)}
            for (o, d), x in r.iterrows()
        ]

    def airport(self, code: str) -> dict:
        code = code.upper()
        f = self.flights[self.flights["origin"] == code]
        scored = f[f["late"].notna()]
        if scored.empty:
            raise UnknownRoute(f"Aéroport inconnu : {code}.", f"Unknown airport: {code}.")
        by_hour = scored.groupby("dep_hour", observed=True)["late"].agg(["mean", "size"])
        dests = (
            scored.groupby("dest", observed=True).agg(flights=("late", "size"), late=("late", "mean"), risk=("risk", "mean"))
            .sort_values("flights", ascending=False).head(8)
        )  # fmt: skip
        info = next((a for a in self.map_airports if a["code"] == code), {})
        return {
            "code": code,
            "city": self.cities.get(code, ""),
            "name": self.airport_names.get(code, ""),
            "lat": info.get("lat"),
            "lon": info.get("lon"),
            "flights": int(len(scored)),
            "late": round(float(scored["late"].mean()), 4),
            "cancelled": round(float(f["cancelled"].mean()), 4),
            "by_hour": [
                {"hour": int(h), "late": round(float(x["mean"]), 4), "flights": int(x["size"])}
                for h, x in by_hour.iterrows()
            ],
            "destinations": [
                {
                    "code": str(d),
                    "city": self.cities.get(str(d), ""),
                    "flights": int(x.flights),
                    "late": round(float(x.late), 4),
                    "risk": round(float(x.risk), 4),
                }
                for d, x in dests.iterrows()
            ],  # fmt: skip
            "carriers": sorted({str(c) for c in scored["carrier"].unique()}),
        }

    # ---------- vols réels ----------

    def search(self, day: str, carrier: str | None = None, number: int | None = None,
               origin: str | None = None, dest: str | None = None, limit: int = 40) -> pd.DataFrame:  # fmt: skip
        f = self.flights[self.flights["flight_date"] == pd.Timestamp(day)]
        if carrier:
            f = f[f["carrier"] == carrier.upper()]
        if number is not None:
            f = f[f["flight_number"] == number]
        if origin:
            f = f[f["origin"] == origin.upper()]
        if dest:
            f = f[f["dest"] == dest.upper()]
        return f.sort_values("dep_min").head(limit)

    def real_flight(self, idx: int, lang: str = "fr") -> dict:
        row = self.flights.loc[idx]
        risk, contrib = self.score(self.flights.loc[[idx]])
        factors = self.explain(row, contrib[0], lang=lang)
        causes = {
            "Compagnie": row["delay_carrier"], "Météo extrême": row["delay_weather"],
            "Contrôle aérien et trafic": row["delay_nas"], "Sûreté": row["delay_security"],
            "Avion arrivé en retard": row["delay_late_aircraft"],
        }  # fmt: skip
        outcome = {
            "cancelled": bool(row["cancelled"]),
            "arr_delay": None if pd.isna(row["arr_delay"]) else int(row["arr_delay"]),
            "dep_delay": None if pd.isna(row["dep_delay"]) else int(row["dep_delay"]),
            "late": None if pd.isna(row["late"]) else bool(row["late"]),
            "causes": [{"cause": k, "minutes": int(v)} for k, v in causes.items() if pd.notna(v) and v > 0],
        }
        return {
            "flight": self.flight_card(row),
            "risk": float(risk[0]),
            "factors": [f.__dict__ for f in factors],
            "outcome": outcome,
        }

    def random_flight(self, rng: np.random.Generator, late: bool | None = None) -> int:
        f = self.flights[self.flights["late"].notna()]
        if late is not None:
            f = f[f["late"] == float(late)]
        return int(rng.choice(f.index.to_numpy()))

    def flight_card(self, r: pd.Series) -> dict:
        return {
            "id": int(r.name),
            "date": r["flight_date"].strftime("%Y-%m-%d"),
            "carrier": str(r["carrier"]),
            "carrier_name": CARRIER_NAMES.get(str(r["carrier"]), str(r["carrier"])),
            "number": None if pd.isna(r["flight_number"]) else int(r["flight_number"]),
            "origin": str(r["origin"]),
            "origin_city": self.cities.get(str(r["origin"]), ""),
            "dest": str(r["dest"]),
            "dest_city": self.cities.get(str(r["dest"]), ""),
            "dep": hm(r["dep_min"]),
            "arr": hm(r["arr_min"]),
        }

    # ---------- vol imaginé ----------

    def _what_if_row(self, carrier: str, origin: str, dest: str, day: Date, dep_min: int) -> tuple[pd.Series, int, int]:
        lk = self.lookups
        route = lk["route"][(lk["route"]["origin"] == origin) & (lk["route"]["dest"] == dest)]
        if route.empty:
            raise UnknownRoute(
                f"Aucun vol {origin} → {dest} dans les données récentes.",
                f"No flight {origin} → {dest} in the recent data.",
            )
        if carrier not in self.categories["carrier"]:
            raise UnknownRoute(f"Compagnie inconnue : {carrier}.", f"Unknown airline: {carrier}.")
        rc = lk["route_carrier"]
        operated = int(
            rc[(rc["origin"] == origin) & (rc["dest"] == dest) & (rc["carrier"] == carrier)]["flights"].sum()
        )
        dist, elapsed = float(route["distance"].iloc[0]), float(route["crs_elapsed"].iloc[0])
        arr_min = int(dep_min + elapsed + float(route["shift"].iloc[0])) % 1440  # heure locale à l'arrivée
        dow, dep_hour, arr_hour = day.weekday(), dep_min // 60, arr_min // 60

        def typical(table: str, keys: dict, col: str, fallback: float) -> float:
            v = self._typical[table].get((*keys.values(), col))
            return fallback if v is None or pd.isna(v) else float(v)

        row = pd.Series({
            "carrier": carrier, "origin": origin, "dest": dest, "month": day.month, "dow": dow,
            "dep_hour": dep_hour, "arr_hour": arr_hour, "dep_min": dep_min, "arr_min": arr_min,
            "distance": dist, "crs_elapsed": elapsed,
            "origin_hour_deps": typical("origin_hour", {"origin": origin, "dow": dow, "dep_hour": dep_hour}, "origin_hour_deps", 5),
            "dest_hour_arrs": typical("dest_hour", {"dest": dest, "dow": dow, "arr_hour": arr_hour}, "dest_hour_arrs", 5),
            "origin_day_deps": typical("origin_day", {"origin": origin, "dow": dow}, "origin_day_deps", 50),
            "tail_leg": typical("carrier_leg", {"carrier": carrier, "dep_hour": dep_hour}, "tail_leg", np.nan),
            "tail_legs_day": typical("carrier_leg", {"carrier": carrier, "dep_hour": dep_hour}, "tail_legs_day", np.nan),
            "holiday_days": self.holiday_days(day),
        })  # fmt: skip
        if not np.isnan(row["tail_leg"]):
            row["tail_leg"], row["tail_legs_day"] = round(row["tail_leg"]), round(row["tail_legs_day"])
        return row, operated, int(route["flights"].iloc[0])

    def _holiday_days(self, day: Date) -> int:
        return int(holiday_distance(pd.Series([pd.Timestamp(day)]), holidays=self.holidays).iloc[0])

    def what_if(
        self, carrier: str, origin: str, dest: str, day: Date, dep_min: int, lang: str = "fr", by_hour: bool = False
    ) -> dict:
        carrier, origin, dest = carrier.upper(), origin.upper(), dest.upper()
        row, operated, route_flights = self._what_if_row(carrier, origin, dest, day, dep_min)
        risk, contrib = self.score(pd.DataFrame([row]))
        result = {
            "flight": {
                "date": day.isoformat(), "carrier": carrier, "carrier_name": CARRIER_NAMES.get(carrier, carrier),
                "origin": origin, "origin_city": self.cities.get(origin, ""), "dest": dest, "dest_city": self.cities.get(dest, ""),
                "dep": hm(dep_min), "arr": hm(row["arr_min"]),
            },
            "risk": float(risk[0]),
            "factors": [f.__dict__ for f in self.explain(row, contrib[0], lang=lang)],
            "carrier_on_route": operated,
            "route_flights": route_flights,
        }  # fmt: skip
        if by_hour:
            hours = list(range(5, 24))
            rows = pd.DataFrame([self._what_if_row(carrier, origin, dest, day, h * 60)[0] for h in hours])
            probs = self.calibrate(self.booster.predict(to_matrix(rows, self.categories)))
            result["by_hour"] = [{"hour": h, "risk": round(float(p), 4)} for h, p in zip(hours, probs, strict=True)]
        return result


def free_memory() -> None:
    """Rend au système la mémoire de travail du chargement (sous Linux, elle reste sinon réservée au processus)."""
    gc.collect()
    pa.default_memory_pool().release_unused()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass  # autre système : sans conséquence


def load_flights(path: Path) -> pd.DataFrame:
    """Mois de démo en mémoire, le plus léger possible (la démo tourne sur une petite instance de 512 Mo)."""
    cols = [c for c in pq.read_schema(path).names if c not in ("origin_city", "dest_city")]
    table = pq.read_table(path, columns=cols, read_dictionary=["carrier", "tail", "origin", "dest"])
    flights = table.to_pandas(split_blocks=True, self_destruct=True)
    del table
    free_memory()
    for col in ("late", "risk"):
        flights[col] = flights[col].astype("float32")
    return flights


def hm(minutes) -> str:
    m = int(minutes)
    return f"{m // 60:02d}:{m % 60:02d}"
