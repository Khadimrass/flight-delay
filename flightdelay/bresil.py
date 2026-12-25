"""Brésil : même modèle que les États-Unis, entraîné sur les données officielles de l'ANAC.

    python -m flightdelay.bresil --out artifacts-br      # entraîne le modèle du site
    python -m flightdelay.bresil --compare 6             # compare les façons de calibrer sur 6 mois de test

L'ANAC (aviation civile brésilienne) publie chaque mois le « Voo Regular Ativo » (VRA) : une ligne par vol avec
l'heure prévue et l'heure réelle. Différence avec BTS : pas d'immatriculation, donc pas de « journée de l'avion »,
et pas de causes de retard. Toutes les heures du fichier sont à l'heure de Brasília : on les remet à l'heure locale.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import time
import unicodedata
from html import unescape
from pathlib import Path
from urllib.parse import quote, unquote, urljoin

import numpy as np
import pandas as pd

from .data import DELAY_THRESHOLD
from .train import CAUSES, train

BASE = "https://sistemas.anac.gov.br/dadosabertos/" + quote("Voos e operações aéreas/Voo Regular Ativo (VRA)/")
FILE_NAME = re.compile(r"VRA_?(\d{4})_?(\d{1,2})\.csv$", re.I)

COLUMNS = {
    "icao empresa aerea": "carrier",
    "numero voo": "flight_number",
    "codigo autorizacao (di)": "di",
    "codigo tipo linha": "line",
    "icao aerodromo origem": "origin",
    "icao aerodromo destino": "dest",
    "partida prevista": "dep_plan",
    "partida real": "dep_real",
    "chegada prevista": "arr_plan",
    "chegada real": "arr_real",
    "situacao voo": "status",
}


# Aéroports qui ont changé de code OACI : nouveau -> ancien (celui de airports_br.csv)
RENAMED = {
    "SBDO": "SSDO",  # Dourados
    "SBJI": "SWJI",  # Ji-Paraná
    "SBPO": "SSPB",  # Pato Branco
    "SBRD": "SWRD",  # Rondonópolis
    "SBSI": "SWSI",  # Sinop
}


def plain(text: str) -> str:
    """« Situação Voo » -> « situacao voo »."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", text).strip().lower()


# --- Téléchargement -------------------------------------------------------------------------------------------


def child_links(html: str, url: str) -> list[str]:
    """Liens d'une page de dossier qui pointent vers l'intérieur de ce dossier."""
    here = unquote(url).lower()
    links = [urljoin(url, unescape(h)) for h in re.findall(r'href="([^"]+)"', html, re.I)]
    return [u for u in links if unquote(u).lower().startswith(here) and unquote(u).lower() != here]


def get(client, url: str, tries: int = 4) -> bytes:
    for attempt in range(tries):
        try:
            r = client.get(url)
            r.raise_for_status()
            return r.content
        except Exception as exc:  # serveur parfois lent : on réessaie, puis on laisse l'erreur remonter
            print(f"  essai {attempt + 1}/{tries} : {type(exc).__name__} {exc}", flush=True)
            if attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1))
    raise AssertionError


def download(raw: Path, months: int) -> list[Path]:
    import httpx

    raw.mkdir(parents=True, exist_ok=True)
    found: dict[tuple[int, int], str] = {}
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        years = sorted(
            (u for u in child_links(get(client, BASE).decode("utf-8", "replace"), BASE) if re.search(r"/\d{4}/?$", u)),
            reverse=True,
        )
        print("Années publiées :", [unquote(u).rstrip("/")[-4:] for u in years][:5], flush=True)
        for year in years:
            for link in child_links(get(client, year).decode("utf-8", "replace"), year):
                files = [link]
                if not FILE_NAME.search(unquote(link)):
                    if not link.endswith("/"):
                        continue
                    files = child_links(get(client, link).decode("utf-8", "replace"), link)
                for f in files:
                    if m := FILE_NAME.search(unquote(f)):
                        found[(int(m[1]), int(m[2]))] = f
            if len(found) >= months:
                break
        out = []
        for y, m in sorted(found)[-months:]:
            path = raw / f"VRA_{y}_{m:02d}.csv"
            if not path.exists():
                path.write_bytes(get(client, found[(y, m)]))
            print(f"{path.name} : {path.stat().st_size / 1e6:.1f} Mo", flush=True)
            out.append(path)
    return out


# --- Nettoyage ------------------------------------------------------------------------------------------------


def read_vra(content: bytes) -> pd.DataFrame:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    lines = text.splitlines()
    # Certains fichiers commencent par « Atualizado em: … » avant la ligne de titres
    start = next((i for i, line in enumerate(lines[:5]) if "partida prevista" in plain(line)), None)
    if start is None:
        raise ValueError(f"Titres introuvables : {lines[:2]}")
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])), sep=";", dtype="string", na_values=["null", ""])
    df.columns = [COLUMNS.get(plain(c), plain(c)) for c in df.columns]
    missing = [c for c in COLUMNS.values() if c not in df]
    if missing:
        raise ValueError(f"Colonnes absentes : {missing} (trouvées : {list(df.columns)})")
    return df[list(COLUMNS.values())]


def parse_dates(values: pd.Series) -> pd.Series:
    """Les deux formats de l'ANAC : 2026-10-01 06:00:00(.000) et 01/10/2026 06:00."""
    v = values.str.strip()
    iso = pd.to_datetime(v.str.slice(0, 16).str.replace("T", " "), format="%Y-%m-%d %H:%M", errors="coerce")
    return iso.fillna(pd.to_datetime(v.str.slice(0, 16), format="%d/%m/%Y %H:%M", errors="coerce"))


def airports() -> pd.DataFrame:
    """Aéroports brésiliens par code OACI (celui de l'ANAC), avec le code IATA que tout le monde connaît (GRU, CGH…)."""
    return pd.read_csv(Path(__file__).with_name("airports_br.csv")).set_index("icao")


def to_local(times: pd.Series, zones: pd.Series) -> pd.Series:
    """Heure de Brasília -> heure locale de l'aéroport."""
    out = times.copy()
    aware = times.dt.tz_localize("Etc/GMT+3")  # Brasília = UTC-3 toute l'année depuis 2019
    for zone in zones.unique():
        here = zones == zone
        out[here] = aware[here].dt.tz_convert(zone).dt.tz_localize(None)
    return out


def miles(lat1, lon1, lat2, lon2) -> np.ndarray:
    a1, o1, a2, o2 = (np.radians(np.asarray(x, dtype=float)) for x in (lat1, lon1, lat2, lon2))
    h = np.sin((a2 - a1) / 2) ** 2 + np.cos(a1) * np.cos(a2) * np.sin((o2 - o1) / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(h))


def clean_vra(raw: pd.DataFrame, places: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int], pd.Series]:
    """Mêmes colonnes que `data.clean`, le compte de ce qui a été écarté à chaque étape, et les aéroports inconnus."""
    count = {"lignes": len(raw)}
    df = raw.drop_duplicates().copy()
    count["doublons"] = len(raw) - len(df)

    def keep(mask: pd.Series, why: str) -> None:
        nonlocal df
        mask = mask.fillna(False).astype(bool)
        count[why] = int((~mask).sum())
        df = df[mask].copy()

    # N = ligne nationale (passagers), DI 0 = vol régulier
    keep((df["line"].str.strip() == "N") & (df["di"].str.strip() == "0"), "hors vols intérieurs réguliers")
    for col in ("dep_plan", "dep_real", "arr_plan", "arr_real"):
        df[col] = parse_dates(df[col])
    keep(df["dep_plan"].notna() & df["arr_plan"].notna(), "horaire prévu absent")
    for side in ("origin", "dest"):
        df[side] = df[side].str.strip().replace(RENAMED)
    ends = pd.concat([df["origin"], df["dest"]])
    unknown = ends[~ends.isin(places.index)].value_counts()
    keep(df["origin"].isin(places.index) & df["dest"].isin(places.index), "aéroport inconnu")

    status = df["status"].map(plain, na_action="ignore")
    df["cancelled"] = (status == "cancelado").fillna(False).astype(bool)
    keep(df["cancelled"] | ((status == "realizado") & df["arr_real"].notna()), "heure réelle absente")

    df["crs_elapsed"] = (df["arr_plan"] - df["dep_plan"]).dt.total_seconds() / 60
    df["dep_delay"] = (df["dep_real"] - df["dep_plan"]).dt.total_seconds() / 60
    df["arr_delay"] = (df["arr_real"] - df["arr_plan"]).dt.total_seconds() / 60
    df.loc[df["cancelled"], ["dep_delay", "arr_delay"]] = np.nan
    keep(df["crs_elapsed"].between(15, 600), "durée prévue impossible")
    keep(df["cancelled"] | df["arr_delay"].between(-180, 1440), "retard impossible (erreur de saisie)")

    df["late"] = np.where(df["cancelled"], np.nan, (df["arr_delay"] >= DELAY_THRESHOLD).astype(float))
    o, d = places.loc[df["origin"]], places.loc[df["dest"]]
    df["dep_plan"] = to_local(df["dep_plan"], pd.Series(o["tz"].to_numpy(), index=df.index))
    df["arr_plan"] = to_local(df["arr_plan"], pd.Series(d["tz"].to_numpy(), index=df.index))
    df["flight_date"] = df["dep_plan"].dt.normalize()
    for side in ("dep", "arr"):
        t = df[f"{side}_plan"].dt
        df[f"{side}_min"] = (t.hour * 60 + t.minute).astype("Int16")
    for side, where in (("origin", o), ("dest", d)):
        df[f"{side}_city"] = where["city"].to_numpy()
        df[side] = where["code"].to_numpy()
    df["distance"] = miles(o["lat"], o["lon"], d["lat"], d["lon"])
    df["flight_number"] = pd.to_numeric(df["flight_number"].str.extract(r"(\d+)")[0], errors="coerce").astype("Int32")
    df["tail"] = pd.Series(pd.NA, index=df.index, dtype="string")
    for col in CAUSES:
        df[col] = np.nan
    for col in ("carrier", "origin", "dest", "origin_city", "dest_city"):
        df[col] = df[col].astype("string")
    for col in ("crs_elapsed", "distance", "dep_delay", "arr_delay", *CAUSES):
        df[col] = df[col].astype("float32")
    count["gardés"] = len(df)
    drop = ["di", "line", "status", "dep_plan", "dep_real", "arr_plan", "arr_real"]
    return df.drop(columns=drop).reset_index(drop=True), count, unknown


# --- Entraînement ---------------------------------------------------------------------------------------------

# Le niveau général des retards change beaucoup d'un mois à l'autre : on règle les probabilités sur plusieurs mois,
# puis on réentraîne avec ces mois-là pour ne rien perdre de récent. Essai sur mai-octobre 2026 : AUC 0,682 et
# 2,1 points d'écart moyen entre risque annoncé et réel, contre 0,673 et 3,2 points avec un seul mois.
SETTINGS = {"valid_months": 6, "refit": True}
OPTIONS = {
    "1 mois": {"valid_months": 1},
    "3 mois": {"valid_months": 3, "refit": True},
    "6 mois": {"valid_months": 6, "refit": True},
    "12 mois": {"valid_months": 12, "refit": True},
}


def prepare(files: list[Path], folder: Path) -> tuple[list[str], dict]:
    """Un fichier parquet propre par mois de départ, et ce qu'il faut savoir sur la qualité des données."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    places, parts, dropped, strangers = airports(), [], {}, []
    for f in files:
        df, count, unknown = clean_vra(read_vra(f.read_bytes()), places)
        for k, v in count.items():
            dropped[k] = dropped.get(k, 0) + v
        parts.append(df)
        strangers.append(unknown)
    data = pd.concat(parts, ignore_index=True)
    # Un vol du 1er du mois peut se trouver dans le fichier voisin : on range par date de départ prévue.
    key = data["flight_date"].dt.strftime("%Y-%m")
    months = sorted({f.stem[4:].replace("_", "-") for f in files})
    for m in months:
        data[key == m].to_parquet(folder / f"{m}.parquet", index=False)
    flown = data[~data["cancelled"]]
    names = pd.concat(strangers).groupby(level=0).sum().sort_values(ascending=False).head(15)
    return months, {
        "nettoyage": dropped,
        "aéroports inconnus": {str(k): int(v) for k, v in names.items()},
        "vitesse suspecte": misplaced(data),
        "annulés": round(float(data["cancelled"].mean()), 4),
        "retard par mois": flown.groupby(flown["flight_date"].dt.strftime("%Y-%m"))["late"].mean().round(4).to_dict(),
        "compagnies": {str(k): int(v) for k, v in data["carrier"].value_counts().items()},
    }


def misplaced(data: pd.DataFrame) -> dict[str, int]:
    """Aéroports sans doute mal placés sur la carte : leurs vols auraient une vitesse impossible (km/h, durée prévue)."""
    speed = data["distance"] * 1.609 / (data["crs_elapsed"] - 25).clip(lower=10) * 60  # 25 min : roulage, montée
    both = pd.concat([speed.groupby(data[side].astype(str)).median() for side in ("origin", "dest")], axis=1).mean(
        axis=1
    )
    return {str(k): round(v) for k, v in both[(both < 120) | (both > 950)].items()}


def holiday_calendar(months: list[str]) -> pd.DatetimeIndex:
    """Jours fériés nationaux, y compris ceux des deux années à venir (pour prédire de futurs vols)."""
    import holidays

    years = range(int(months[0][:4]) - 1, int(months[-1][:4]) + 3)
    return pd.DatetimeIndex(pd.to_datetime(sorted(holidays.country_holidays("BR", years=years))))


def announced(metrics: dict) -> float:
    """Risque moyen annoncé sur le mois de test : à comparer au taux de retard réel."""
    rows = metrics["reliability"]
    return sum(r["predicted"] * r["n"] for r in rows) / sum(r["n"] for r in rows)


def compare(folder: Path, out: Path, months: list[str], tests: int) -> list[dict]:
    """Chaque façon de calibrer, sur les mêmes mois de test."""
    days, rows = holiday_calendar(months), []
    for back in range(tests):
        kept = months[: len(months) - back]
        part = out / "partie"
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir(parents=True)
        for m in kept:
            shutil.copy(folder / f"{m}.parquet", part)
        for name, options in OPTIONS.items():
            if len(kept) < options["valid_months"] + 2:
                continue
            m = train(part, out / "essai", country="br", holidays=days, **options)
            rows.append(
                {
                    "test": kept[-1],
                    "réglage": name,
                    "auc": m["model"]["roc_auc"],
                    "auc_règle": m["baseline_carrier_hour"]["roc_auc"],
                    "brier": m["model"]["brier"],
                    "annoncé": round(announced(m), 4),
                    "réel": m["base_rate_test"],
                    "top10": m["top10_late_rate"],
                }
            )
            print(rows[-1], flush=True)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=25)
    ap.add_argument("--raw", type=Path, default=Path("data/bresil"))
    ap.add_argument("--clean", type=Path, default=Path("data/bresil-clean"))
    ap.add_argument("--out", type=Path, default=Path("artifacts-br"))
    ap.add_argument(
        "--since", default="", help="AAAA-MM du modèle publié : ne rien faire si l'ANAC n'a pas de mois plus récent"
    )
    ap.add_argument("--compare", type=int, default=0, help="nombre de mois de test pour comparer les calibrations")
    args = ap.parse_args(argv)
    # Mois de plus que nécessaire : chaque mois de test garde ainsi deux ans d'historique
    files = download(args.raw, args.months + max(0, args.compare - 1))
    new = files[-1].stem[4:].replace("_", "-") > args.since
    if output := os.environ.get("GITHUB_OUTPUT"):
        with open(output, "a") as fh:
            fh.write(f"new={str(new).lower()}\n")
    if not new:
        print(f"Rien de nouveau depuis {args.since}")
        return 0
    months, about = prepare(files, args.clean)
    print(json.dumps(about, ensure_ascii=False, indent=1), flush=True)
    if args.compare:
        rows = compare(args.clean, args.out / "comparaison", months, args.compare)
        table = pd.DataFrame(rows)
        table["écart"] = (table["annoncé"] - table["réel"]).abs()
        print(table.to_string(index=False))
        print(table.groupby("réglage")[["auc", "auc_règle", "brier", "écart"]].mean().round(4).to_string())
        shutil.rmtree(args.out / "comparaison")
    for old in months[: -args.months]:
        (args.clean / f"{old}.parquet").unlink()
    m = train(args.clean, args.out, country="br", holidays=holiday_calendar(months), **SETTINGS)
    print(json.dumps({k: m[k] for k in ("months", "rows", "base_rate_test", "model", "top10_late_rate")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
