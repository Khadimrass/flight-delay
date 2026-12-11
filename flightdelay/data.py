"""Téléchargement et nettoyage des données BTS « Reporting Carrier On-Time Performance ».

Chaque mois, le ministère américain des Transports (BTS) publie une ligne par vol intérieur des grandes compagnies :
horaire prévu, horaire réel, retard, annulation. On garde ici seulement les colonnes utiles au modèle.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

BTS_URL = (
    "https://transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{year}_{month}.zip"
)

# Nom dans le fichier BTS -> nom interne
COLUMNS = {
    "FlightDate": "flight_date",
    "Reporting_Airline": "carrier",
    "Flight_Number_Reporting_Airline": "flight_number",
    "Tail_Number": "tail",
    "Origin": "origin",
    "OriginCityName": "origin_city",
    "Dest": "dest",
    "DestCityName": "dest_city",
    "CRSDepTime": "crs_dep",
    "CRSArrTime": "crs_arr",
    "CRSElapsedTime": "crs_elapsed",
    "Distance": "distance",
    "DepDelay": "dep_delay",
    "ArrDelay": "arr_delay",
    "Cancelled": "cancelled",
    "Diverted": "diverted",
    "CarrierDelay": "delay_carrier",
    "WeatherDelay": "delay_weather",
    "NASDelay": "delay_nas",
    "SecurityDelay": "delay_security",
    "LateAircraftDelay": "delay_late_aircraft",
}

DELAY_THRESHOLD = 15  # minutes : définition officielle d'un vol « en retard » aux États-Unis


def month_url(year: int, month: int) -> str:
    return BTS_URL.format(year=year, month=month)


def previous_months(start: date, count: int) -> list[tuple[int, int]]:
    """Les `count` mois avant `start` (exclu), du plus récent au plus ancien."""
    out, y, m = [], start.year, start.month
    for _ in range(count):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        out.append((y, m))
    return out


def read_bts_zip(content: bytes) -> pd.DataFrame:
    """Lit le CSV contenu dans un zip mensuel BTS et renvoie les colonnes utiles, renommées."""
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
        with zf.open(name) as fh:
            header = pd.read_csv(fh, nrows=0).columns
    lookup = {c.lower(): c for c in header}
    missing = [c for c in COLUMNS if c.lower() not in lookup]
    if missing:
        raise ValueError(f"Colonnes absentes du fichier BTS : {missing}")
    usecols = [lookup[c.lower()] for c in COLUMNS]
    with zipfile.ZipFile(io.BytesIO(content)) as zf, zf.open(name) as fh:
        raw = pd.read_csv(fh, usecols=usecols, dtype={lookup["tail_number"]: "string"}, low_memory=False)
    return raw.rename(columns={lookup[k.lower()]: v for k, v in COLUMNS.items()})


def hhmm_to_minutes(values: pd.Series) -> pd.Series:
    """1435 -> 875 (minutes depuis minuit). 2400 est ramené à 23 h 59."""
    v = pd.to_numeric(values, errors="coerce").clip(upper=2359)
    return (v // 100) * 60 + (v % 100)


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Types compacts, heures en minutes, cible `late` (arrivée ≥ 15 min de retard).

    Les vols déroutés sont retirés (pas d'heure d'arrivée comparable). Les vols annulés sont gardés avec
    `late` manquant : ils servent aux statistiques, pas à l'entraînement du modèle de retard.
    """
    df = raw.copy()
    df["flight_date"] = pd.to_datetime(df["flight_date"])
    df["dep_min"] = hhmm_to_minutes(df.pop("crs_dep")).astype("Int16")
    df["arr_min"] = hhmm_to_minutes(df.pop("crs_arr")).astype("Int16")
    df["cancelled"] = df["cancelled"].fillna(0).astype(bool)
    df["diverted"] = df["diverted"].fillna(0).astype(bool)
    df = df[~df["diverted"]].drop(columns="diverted")
    df = df.dropna(subset=["dep_min", "arr_min", "distance", "origin", "dest", "carrier"])
    df["late"] = np.where(df["cancelled"], np.nan, (df["arr_delay"] >= DELAY_THRESHOLD).astype(float))
    df = df[df["cancelled"] | df["arr_delay"].notna()]
    for col in ("carrier", "origin", "dest", "origin_city", "dest_city"):
        df[col] = df[col].astype("string")
    df["tail"] = df["tail"].astype("string").str.strip().replace("", pd.NA)
    df["flight_number"] = df["flight_number"].astype("Int32")
    for col in ("crs_elapsed", "distance", "dep_delay", "arr_delay") + tuple(c for c in df if c.startswith("delay_")):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float32")
    return df.reset_index(drop=True)


def load_months(folder: Path) -> pd.DataFrame:
    files = sorted(Path(folder).glob("*.parquet"))
    if not files:
        raise FileNotFoundError(f"Aucun fichier mensuel dans {folder}")
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
