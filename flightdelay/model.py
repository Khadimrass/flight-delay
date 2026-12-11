"""Chargement des artefacts et prédiction, utilisés par l'API.

Deux façons de prédire :
- un vol réel du mois de test (toutes les variables sont connues, et on peut comparer avec ce qui s'est passé) ;
- un vol imaginé (« et si ») : compagnie, route, date et heure ; le trafic et la journée de l'avion prennent
  leurs valeurs habituelles.
"""

from __future__ import annotations

import gc
import json
from dataclasses import dataclass
from datetime import date as Date
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .features import FEATURES, holiday_distance, to_matrix

CARRIER_NAMES = {
    "9E": "Endeavor Air", "AA": "American Airlines", "AS": "Alaska Airlines", "B6": "JetBlue", "C5": "CommuteAir",
    "DL": "Delta Air Lines", "EV": "ExpressJet", "F9": "Frontier", "G4": "Allegiant", "G7": "GoJet",
    "HA": "Hawaiian Airlines", "MQ": "Envoy Air", "NK": "Spirit", "OH": "PSA Airlines", "OO": "SkyWest",
    "PT": "Piedmont", "QX": "Horizon Air", "UA": "United Airlines", "WN": "Southwest", "YX": "Republic Airways",
    "ZW": "Air Wisconsin",
}  # fmt: skip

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
    pass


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
        self.metrics = json.loads((folder / "metrics.json").read_text())
        self.stats = json.loads((folder / "stats.json").read_text())
        self.flights = load_flights(folder / "flights.parquet")
        self.lookups = {p.stem: pd.read_parquet(p) for p in (folder / "lookups").glob("*.parquet")}
        self.categories = self.meta["categories"]
        self.cities = dict(zip(self.lookups["airports"]["code"], self.lookups["airports"]["city"], strict=True))

    # ---------- calcul ----------

    def calibrate(self, raw: np.ndarray) -> np.ndarray:
        return np.interp(raw, self.cal_x, self.cal_y)

    def score(self, rows: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        X = to_matrix(rows, self.categories)
        raw = self.booster.predict(X)
        contrib = self.booster.predict(X, pred_contrib=True)
        return self.calibrate(raw), contrib

    def explain(self, row: pd.Series, contrib: np.ndarray, top: int = 6) -> list[Factor]:
        grouped: dict[str, float] = {}
        for feature, value in zip(FEATURES, contrib[: len(FEATURES)], strict=True):
            key = GROUPS.get(feature, feature)
            grouped[key] = grouped.get(key, 0.0) + float(value)
        factors = [Factor(k, *self._describe(k, row), round(v, 3)) for k, v in grouped.items()]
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

    def real_flight(self, idx: int) -> dict:
        row = self.flights.loc[idx]
        risk, contrib = self.score(self.flights.loc[[idx]])
        factors = self.explain(row, contrib[0])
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

    def what_if(self, carrier: str, origin: str, dest: str, day: Date, dep_min: int) -> dict:
        carrier, origin, dest = carrier.upper(), origin.upper(), dest.upper()
        lk = self.lookups
        route = lk["route"][(lk["route"]["origin"] == origin) & (lk["route"]["dest"] == dest)]
        if route.empty:
            raise UnknownRoute(f"Aucun vol {origin} → {dest} dans les données récentes.")
        if carrier not in self.categories["carrier"]:
            raise UnknownRoute(f"Compagnie inconnue : {carrier}.")
        rc = lk["route_carrier"]
        operated = int(
            rc[(rc["origin"] == origin) & (rc["dest"] == dest) & (rc["carrier"] == carrier)]["flights"].sum()
        )
        dist, elapsed = float(route["distance"].iloc[0]), float(route["crs_elapsed"].iloc[0])
        arr_min = min(dep_min + int(elapsed), 23 * 60 + 59)
        dow, dep_hour, arr_hour = day.weekday(), dep_min // 60, arr_min // 60

        def typical(table: str, keys: dict, col: str, fallback: float) -> float:
            t = lk[table]
            for k, v in keys.items():
                t = t[t[k] == v]
            return float(t[col].iloc[0]) if len(t) else fallback

        row = pd.Series({
            "carrier": carrier, "origin": origin, "dest": dest, "month": day.month, "dow": dow,
            "dep_hour": dep_hour, "arr_hour": arr_hour, "dep_min": dep_min, "arr_min": arr_min,
            "distance": dist, "crs_elapsed": elapsed,
            "origin_hour_deps": typical("origin_hour", {"origin": origin, "dow": dow, "dep_hour": dep_hour}, "origin_hour_deps", 5),
            "dest_hour_arrs": typical("dest_hour", {"dest": dest, "dow": dow, "arr_hour": arr_hour}, "dest_hour_arrs", 5),
            "origin_day_deps": typical("origin_day", {"origin": origin, "dow": dow}, "origin_day_deps", 50),
            "tail_leg": typical("carrier_leg", {"carrier": carrier, "dep_hour": dep_hour}, "tail_leg", np.nan),
            "tail_legs_day": typical("carrier_leg", {"carrier": carrier, "dep_hour": dep_hour}, "tail_legs_day", np.nan),
            "holiday_days": int(holiday_distance(pd.Series([pd.Timestamp(day)])).iloc[0]),
        })  # fmt: skip
        if not np.isnan(row["tail_leg"]):
            row["tail_leg"], row["tail_legs_day"] = round(row["tail_leg"]), round(row["tail_legs_day"])
        risk, contrib = self.score(pd.DataFrame([row]))
        return {
            "flight": {
                "date": day.isoformat(), "carrier": carrier, "carrier_name": CARRIER_NAMES.get(carrier, carrier),
                "origin": origin, "origin_city": self.cities.get(origin, ""), "dest": dest, "dest_city": self.cities.get(dest, ""),
                "dep": hm(dep_min), "arr": hm(arr_min),
            },
            "risk": float(risk[0]),
            "factors": [f.__dict__ for f in self.explain(row, contrib[0])],
            "carrier_on_route": operated,
        }  # fmt: skip


def load_flights(path: Path) -> pd.DataFrame:
    """Mois de démo en mémoire, le plus léger possible (la démo tourne sur une petite instance de 512 Mo)."""
    cols = [c for c in pq.read_schema(path).names if c not in ("origin_city", "dest_city")]
    table = pq.read_table(path, columns=cols, read_dictionary=["carrier", "tail", "origin", "dest"])
    flights = table.to_pandas()
    del table
    gc.collect()
    pa.default_memory_pool().release_unused()
    for col in ("late", "risk"):
        flights[col] = flights[col].astype("float32")
    return flights


def hm(minutes) -> str:
    m = int(minutes)
    return f"{m // 60:02d}:{m % 60:02d}"
