"""Variables du modèle. Toutes sont connues dès la publication des horaires, donc avant le jour du vol :
aucune n'utilise ce qui se passe le jour même (météo réelle, retard du vol précédent…).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

CATEGORICAL = ["carrier", "origin", "dest"]
NUMERIC = [
    "month",
    "dow",
    "dep_hour",
    "arr_hour",
    "dep_min",
    "distance",
    "crs_elapsed",
    "origin_hour_deps",
    "dest_hour_arrs",
    "origin_day_deps",
    "tail_leg",
    "tail_legs_day",
    "holiday_days",
]
FEATURES = CATEGORICAL + NUMERIC

# Libellés lisibles pour l'explication d'une prédiction
LABELS = {
    "carrier": "Compagnie",
    "origin": "Aéroport de départ",
    "dest": "Aéroport d'arrivée",
    "month": "Mois",
    "dow": "Jour de la semaine",
    "dep_hour": "Heure de départ",
    "arr_hour": "Heure d'arrivée",
    "dep_min": "Heure de départ",
    "distance": "Distance",
    "crs_elapsed": "Durée prévue",
    "origin_hour_deps": "Trafic au départ à cette heure",
    "dest_hour_arrs": "Trafic à l'arrivée à cette heure",
    "origin_day_deps": "Trafic du jour au départ",
    "tail_leg": "Rang du vol dans la journée de l'avion",
    "tail_legs_day": "Nombre de vols de l'avion ce jour-là",
    "holiday_days": "Proximité d'un jour férié",
}


def holiday_distance(dates: pd.Series, cap: int = 10, holidays: pd.DatetimeIndex | None = None) -> pd.Series:
    """Nombre de jours jusqu'au jour férié le plus proche, plafonné (fériés fédéraux américains par défaut)."""
    d = pd.to_datetime(dates)
    hol = holidays
    if hol is None:
        hol = USFederalHolidayCalendar().holidays(d.min() - pd.Timedelta(days=40), d.max() + pd.Timedelta(days=40))
    if len(hol) == 0:
        return pd.Series(cap, index=dates.index, dtype="int16")
    uniq = pd.Series(pd.to_datetime(d.unique()))
    h = hol.values.astype("datetime64[D]").astype("int64")
    u = uniq.values.astype("datetime64[D]").astype("int64")
    dist = np.abs(u[:, None] - h[None, :]).min(axis=1).clip(max=cap)
    mapping = dict(zip(uniq, dist, strict=True))
    return d.map(mapping).astype("int16")


def add_features(df: pd.DataFrame, holidays: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Ajoute les variables calculées à partir du programme des vols (vols annulés compris)."""
    out = df.copy()
    out["month"] = out["flight_date"].dt.month.astype("int8")
    out["dow"] = out["flight_date"].dt.day_of_week.astype("int8")  # 0 = lundi
    out["dep_hour"] = (out["dep_min"] // 60).astype("int8")
    out["arr_hour"] = (out["arr_min"] // 60).astype("int8")
    out["dep_min"] = out["dep_min"].astype("int16")

    out["origin_hour_deps"] = out.groupby(["flight_date", "origin", "dep_hour"], observed=True)["carrier"].transform(
        "size"
    )
    out["dest_hour_arrs"] = out.groupby(["flight_date", "dest", "arr_hour"], observed=True)["carrier"].transform("size")
    out["origin_day_deps"] = out.groupby(["flight_date", "origin"], observed=True)["carrier"].transform("size")

    has_tail = out["tail"].notna()
    g = out[has_tail].groupby(["flight_date", "tail"], observed=True)["dep_min"]
    out["tail_leg"] = np.nan
    out["tail_legs_day"] = np.nan
    out.loc[has_tail, "tail_leg"] = g.rank(method="first")
    out.loc[has_tail, "tail_legs_day"] = g.transform("size")
    out["holiday_days"] = holiday_distance(out["flight_date"], holidays=holidays)

    for col in ("origin_hour_deps", "dest_hour_arrs", "origin_day_deps"):
        out[col] = out[col].astype("int32")
    out[["tail_leg", "tail_legs_day"]] = out[["tail_leg", "tail_legs_day"]].astype("float32")
    return out


def to_matrix(df: pd.DataFrame, categories: dict[str, list[str]]) -> pd.DataFrame:
    """Tableau prêt pour LightGBM : catégories figées sur celles vues à l'entraînement (inconnues -> manquant)."""
    X = df[FEATURES].copy()
    for col in CATEGORICAL:
        X[col] = pd.Categorical(X[col].astype("string"), categories=categories[col])
    for col in NUMERIC:
        X[col] = pd.to_numeric(X[col], errors="coerce").astype("float32")
    return X


def clock_shift(df: pd.DataFrame) -> pd.Series:
    """Décalage horaire entre départ et arrivée, en minutes : arrivée − départ − durée, ramené entre −12 h et +12 h."""
    gap = df["arr_min"].astype("float64") - df["dep_min"].astype("float64") - df["crs_elapsed"].astype("float64")
    return (gap + 720) % 1440 - 720


def typical_lookups(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Valeurs habituelles pour le mode « et si » (un vol imaginé à partir d'une route et d'une heure)."""
    df = df.assign(shift=clock_shift(df))
    return {
        "origin_hour": df.groupby(["origin", "dow", "dep_hour"], observed=True)["origin_hour_deps"]
        .median()
        .reset_index(),
        "dest_hour": df.groupby(["dest", "dow", "arr_hour"], observed=True)["dest_hour_arrs"].median().reset_index(),
        "origin_day": df.groupby(["origin", "dow"], observed=True)["origin_day_deps"].median().reset_index(),
        "carrier_leg": df.groupby(["carrier", "dep_hour"], observed=True)[["tail_leg", "tail_legs_day"]]
        .median()
        .reset_index(),
        "route": df.groupby(["origin", "dest"], observed=True)
        .agg(
            distance=("distance", "median"),
            crs_elapsed=("crs_elapsed", "median"),
            shift=("shift", "median"),
            flights=("carrier", "size"),
        )
        .reset_index(),
        "route_carrier": df.groupby(["origin", "dest", "carrier"], observed=True)
        .size()
        .rename("flights")
        .reset_index(),
    }
