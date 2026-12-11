"""Données factices au format BTS, pour les tests et le développement hors ligne.

Les retards suivent quelques règles connues (soirée, aéroports chargés, avions qui enchaînent les vols)
pour vérifier que le modèle sait les retrouver. Ce ne sont pas de vraies données.
"""

from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd

AIRPORTS = {
    "ATL": "Atlanta, GA", "ORD": "Chicago, IL", "DFW": "Dallas/Fort Worth, TX", "DEN": "Denver, CO",
    "LAX": "Los Angeles, CA", "JFK": "New York, NY", "SFO": "San Francisco, CA", "SEA": "Seattle, WA",
    "MIA": "Miami, FL", "BOS": "Boston, MA", "PHX": "Phoenix, AZ", "MSP": "Minneapolis, MN",
}  # fmt: skip
CONGESTED = {"ORD": 0.5, "JFK": 0.45, "SFO": 0.35, "ATL": 0.2}
CARRIERS = {"AA": 0.1, "DL": -0.25, "UA": 0.05, "WN": 0.0, "B6": 0.35, "NK": 0.3}


def generate(year: int = 2026, months: tuple[int, ...] = (1, 2, 3, 4), tails: int = 120, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    codes = list(AIRPORTS)
    rows = []
    for month in months:
        for day in pd.date_range(f"{year}-{month:02d}-01", periods=pd.Period(f"{year}-{month:02d}").days_in_month):
            for t in range(tails):
                carrier = list(CARRIERS)[t % len(CARRIERS)]
                where = codes[(t * 7 + day.day) % len(codes)]
                minute = int(rng.integers(5 * 60, 9 * 60))
                legs = int(rng.integers(2, 6))
                for leg in range(1, legs + 1):
                    dest = codes[int(rng.integers(len(codes)))]
                    if dest == where:
                        dest = codes[(codes.index(where) + 1) % len(codes)]
                    duration = int(rng.integers(70, 320))
                    dep, arr = minute, minute + duration
                    if arr >= 24 * 60 - 1:
                        break
                    logit = (
                        -1.9 + 0.12 * (dep / 60 - 12) + CONGESTED.get(where, 0) + CARRIERS[carrier]
                        + 0.25 * (leg - 1) + (0.6 if day.month == 12 and day.day > 18 else 0)
                    )  # fmt: skip
                    late = rng.random() < 1 / (1 + np.exp(-logit))
                    cancelled = rng.random() < 0.015
                    arr_delay = float(rng.integers(15, 180)) if late else float(rng.integers(-25, 14))
                    rows.append({
                        "FlightDate": day.strftime("%Y-%m-%d"), "Reporting_Airline": carrier,
                        "Flight_Number_Reporting_Airline": 100 + t * 10 + leg, "Tail_Number": f"N{t:03d}{carrier}",
                        "Origin": where, "OriginCityName": AIRPORTS[where], "Dest": dest, "DestCityName": AIRPORTS[dest],
                        "CRSDepTime": (dep // 60) * 100 + dep % 60, "CRSArrTime": (arr // 60) * 100 + arr % 60,
                        "CRSElapsedTime": duration, "Distance": duration * 7.5,
                        "DepDelay": None if cancelled else arr_delay - 5, "ArrDelay": None if cancelled else arr_delay,
                        "Cancelled": float(cancelled), "Diverted": 0.0,
                        "CarrierDelay": arr_delay * 0.4 if late and not cancelled else None,
                        "WeatherDelay": 0.0 if late and not cancelled else None,
                        "NASDelay": arr_delay * 0.2 if late and not cancelled else None,
                        "SecurityDelay": 0.0 if late and not cancelled else None,
                        "LateAircraftDelay": arr_delay * 0.4 if late and not cancelled else None,
                    })  # fmt: skip
                    where, minute = dest, arr + int(rng.integers(35, 90))
    return pd.DataFrame(rows)


def as_bts_zip(raw: pd.DataFrame, year: int, month: int) -> bytes:
    """Emballe un mois au format des fichiers PREZIP de BTS (un CSV dans un zip, avec des colonnes en plus)."""
    sub = raw[raw["FlightDate"].str.startswith(f"{year}-{month:02d}")].copy()
    sub.insert(0, "Year", year)
    sub["Unused_Column"] = "x"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            f"On_Time_Reporting_Carrier_On_Time_Performance_(1987_present)_{year}_{month}.csv", sub.to_csv(index=False)
        )
    return buf.getvalue()
