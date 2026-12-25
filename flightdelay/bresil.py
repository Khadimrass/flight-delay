"""Essai Brésil : même modèle que les États-Unis, entraîné sur les données officielles de l'ANAC.

    python -m flightdelay.bresil --months 25 --raw data/bresil --out essai-bresil

L'ANAC (aviation civile brésilienne) publie chaque mois le « Voo Regular Ativo » (VRA) : une ligne par vol avec
l'heure prévue et l'heure réelle. Différence avec BTS : pas d'immatriculation, donc pas de « journée de l'avion »,
et pas de causes de retard. Cet essai ne publie rien : il écrit seulement des scores.
"""

from __future__ import annotations

import argparse
import io
import json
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
    import airportsdata

    rows = [(c, a["city"] or a["name"], a["lat"], a["lon"]) for c, a in airportsdata.load("ICAO").items()]
    return pd.DataFrame(rows, columns=["code", "city", "lat", "lon"]).set_index("code")


def miles(lat1, lon1, lat2, lon2) -> np.ndarray:
    a1, o1, a2, o2 = (np.radians(np.asarray(x, dtype=float)) for x in (lat1, lon1, lat2, lon2))
    h = np.sin((a2 - a1) / 2) ** 2 + np.cos(a1) * np.cos(a2) * np.sin((o2 - o1) / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(h))


def clean_vra(raw: pd.DataFrame, places: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Mêmes colonnes que `data.clean`, et le compte de ce qui a été écarté à chaque étape."""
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
    df["flight_date"] = df["dep_plan"].dt.normalize()
    for side in ("dep", "arr"):
        t = df[f"{side}_plan"].dt
        df[f"{side}_min"] = (t.hour * 60 + t.minute).astype("Int16")
    for side in ("origin", "dest"):
        df[f"{side}_city"] = places["city"].reindex(df[side]).to_numpy()
    o, d = places.reindex(df["origin"]), places.reindex(df["dest"])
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
    return df.drop(columns=drop).reset_index(drop=True), count


# --- Contrôles et essai ---------------------------------------------------------------------------------------


def quality(df: pd.DataFrame) -> dict:
    """Ce qui pourrait rendre un bon score trompeur."""
    flown = df[~df["cancelled"]]
    by = flown.groupby("carrier").agg(
        vols=("late", "size"),
        retard=("late", "mean"),
        exactement_a_l_heure=("arr_delay", lambda s: float((s == 0).mean())),
    )
    # Heures toutes en heure de Brasília ou locales ? Manaus (UTC-4) le montre : à l'heure locale, la durée
    # apparente diffère d'environ deux heures entre l'aller et le retour.
    route = df.groupby(["origin", "dest"])["crs_elapsed"].median()
    clock = {
        f"{a}-{b}": [float(route.get((a, b), np.nan)), float(route.get((b, a), np.nan))]
        for a, b in (("SBGR", "SBEG"), ("SBBR", "SBEG"), ("SBGR", "SBCY"), ("SBGR", "SBRB"))
    }
    return {
        "vols": len(df),
        "annulés": round(float(df["cancelled"].mean()), 4),
        "retard": round(float(flown["late"].mean()), 4),
        "retard_par_mois": flown.groupby(flown["flight_date"].dt.strftime("%Y-%m"))["late"].mean().round(4).to_dict(),
        "compagnies": by[by["vols"] >= 1000].round(4).reset_index().to_dict("records"),
        "durée_prévue_aller_retour": clock,
    }


def run(files: list[Path], out: Path, tests: int) -> dict:
    import holidays

    places = airports()
    clean_dir = out / "clean"
    shutil.rmtree(clean_dir, ignore_errors=True)
    clean_dir.mkdir(parents=True)
    parts, dropped = [], {}
    for f in files:
        df, count = clean_vra(read_vra(f.read_bytes()), places)
        for k, v in count.items():
            dropped[k] = dropped.get(k, 0) + v
        parts.append(df)
    data = pd.concat(parts, ignore_index=True)
    # Un vol du 1er du mois peut se trouver dans le fichier voisin : on range par date de départ prévue.
    key = data["flight_date"].dt.strftime("%Y-%m")
    wanted = {f.stem[4:].replace("_", "-") for f in files}
    data = data[key.isin(wanted)].reset_index(drop=True)
    key = data["flight_date"].dt.strftime("%Y-%m")
    months = sorted(wanted)
    years = range(int(months[0][:4]) - 1, int(months[-1][:4]) + 2)
    days = pd.DatetimeIndex(pd.to_datetime(sorted(holidays.country_holidays("BR", years=years))))

    results = []
    for back in range(tests):
        kept = months[: len(months) - back]
        shutil.rmtree(clean_dir)
        clean_dir.mkdir()
        for m in kept:
            data[key == m].to_parquet(clean_dir / f"{m}.parquet", index=False)
        art = out / f"modele-{kept[-1]}"
        metrics = train(clean_dir, art, holidays=days)
        metrics["importance"] = json.loads((art / "stats.json").read_text())["importance"]
        results.append(metrics)
        print(kept[-1], metrics["model"], metrics["baseline_carrier_hour"], flush=True)
    report = {"nettoyage": dropped, "qualité": quality(data), "essais": results}
    (out / "rapport.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    (out / "rapport.md").write_text(to_markdown(report))
    return report


def to_markdown(r: dict) -> str:
    lines = ["## Essai Brésil (ANAC)", "", "| Mois de test | Vols | Retards | AUC modèle | AUC règle simple |"]
    lines += ["|---|---|---|---|---|"]
    for m in r["essais"]:
        lines.append(
            f"| {m['months']['test']} | {m['rows']['test']} | {m['base_rate_test']:.1%} "
            f"| {m['model']['roc_auc']} | {m['baseline_carrier_hour']['roc_auc']} |"
        )
    lines += ["", "```json", json.dumps(r, ensure_ascii=False, indent=1), "```"]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=25)
    ap.add_argument("--tests", type=int, default=3, help="nombre de mois de test, du plus récent au plus ancien")
    ap.add_argument("--raw", type=Path, default=Path("data/bresil"))
    ap.add_argument("--out", type=Path, default=Path("essai-bresil"))
    args = ap.parse_args(argv)
    # Mois de plus que nécessaire : chaque test garde ainsi deux ans d'historique
    report = run(download(args.raw, args.months + args.tests - 1), args.out, args.tests)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
