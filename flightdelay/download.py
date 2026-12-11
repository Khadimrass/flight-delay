"""Télécharge les derniers mois publiés par BTS et les enregistre nettoyés, un fichier Parquet par mois.

    python -m flightdelay.download --months 25 --out data/clean

BTS publie avec environ deux à trois mois de décalage : on remonte depuis le mois en cours et on saute les mois
pas encore disponibles.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date
from pathlib import Path

import httpx

from .data import clean, month_url, previous_months, read_bts_zip


def fetch(url: str, attempts: int = 4) -> bytes | None:
    for i in range(attempts):
        try:
            r = httpx.get(url, timeout=300, follow_redirects=True, headers={"User-Agent": "flight-delay-research/1.0"})
        except httpx.HTTPError as err:
            print(f"  erreur réseau ({err}), nouvel essai", flush=True)
            time.sleep(10 * (i + 1))
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 200 and r.content[:2] == b"PK":
            return r.content
        print(f"  réponse inattendue {r.status_code}, nouvel essai", flush=True)
        time.sleep(10 * (i + 1))
    raise RuntimeError(f"Téléchargement impossible : {url}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=25)
    ap.add_argument("--out", type=Path, default=Path("data/clean"))
    ap.add_argument("--lookback", type=int, default=30, help="nombre de mois maximum à remonter")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    got = 0
    for year, month in previous_months(date.today().replace(day=1), args.lookback + 1):
        if got == args.months:
            break
        target = args.out / f"{year}-{month:02d}.parquet"
        if target.exists():
            print(f"{year}-{month:02d} : déjà présent", flush=True)
            got += 1
            continue
        content = fetch(month_url(year, month))
        if content is None:
            if got == 0:
                print(f"{year}-{month:02d} : pas encore publié", flush=True)
                continue
            print(f"{year}-{month:02d} : introuvable, arrêt", flush=True)
            break
        df = clean(read_bts_zip(content))
        df.to_parquet(target, index=False)
        print(f"{year}-{month:02d} : {len(df):,} vols".replace(",", " "), flush=True)
        got += 1
    if got < args.months:
        print(f"Seulement {got} mois récupérés sur {args.months}", file=sys.stderr)
    return 0 if got else 1


if __name__ == "__main__":
    raise SystemExit(main())
