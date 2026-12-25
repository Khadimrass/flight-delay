"""Télécharge les derniers mois publiés par BTS et les enregistre nettoyés, un fichier Parquet par mois.

    python -m flightdelay.download --months 25 --out data/clean
    python -m flightdelay.download --since 2026-09      # ne fait rien s'il n'y a pas de mois plus récent

BTS publie avec un mois et demi environ de décalage, entre le 15 et le 20 : on remonte depuis le mois en cours et on
saute les mois pas encore disponibles. Le serveur répond parfois 404 pour un mois absent, et parfois coupe la connexion :
dans les deux cas, tant qu'aucun mois n'est trouvé, on essaie le précédent.
"""

from __future__ import annotations

import argparse
import os
import time
from datetime import date
from pathlib import Path

import httpx

from .data import clean, month_url, previous_months, read_bts_zip

# Au-delà, un serveur muet n'est plus un simple retard de publication : le workflow doit échouer pour prévenir.
MAX_AGE_MONTHS = 4


class Unreachable(RuntimeError):
    """Le serveur ne répond pas, ou pas avec un fichier zip."""


def fetch(url: str, attempts: int = 4) -> bytes | None:
    """Le contenu du zip, ou None si le mois n'existe pas (404)."""
    for i in range(attempts):
        if i:
            time.sleep(10 * i)
        try:
            r = httpx.get(url, timeout=300, follow_redirects=True, headers={"User-Agent": "flight-delay-research/1.0"})
        except httpx.HTTPError as err:
            print(f"  erreur réseau ({err}), essai {i + 1}/{attempts}", flush=True)
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 200 and r.content[:2] == b"PK":
            return r.content
        print(f"  réponse inattendue {r.status_code}, essai {i + 1}/{attempts}", flush=True)
    raise Unreachable(f"Téléchargement impossible : {url}")


def parse_month(text: str) -> tuple[int, int]:
    year, month = text.split("-")
    return int(year), int(month)


def age_in_months(today: date, month: tuple[int, int]) -> int:
    return (today.year - month[0]) * 12 + today.month - month[1]


def report(new: bool) -> None:
    """Dit à GitHub Actions s'il faut réentraîner le modèle."""
    if path := os.environ.get("GITHUB_OUTPUT"):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"new={'true' if new else 'false'}\n")


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=25)
    ap.add_argument("--out", type=Path, default=Path("data/clean"))
    ap.add_argument("--lookback", type=int, default=30, help="nombre de mois maximum à remonter")
    ap.add_argument(
        "--since", type=parse_month, help="dernier mois du modèle publié : s'arrête s'il n'y a rien de plus récent"
    )
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    today = today or date.today()

    kept: list[Path] = []
    silent = 0  # mois récents pour lesquels le serveur n'a pas répondu
    for year, month in previous_months(today.replace(day=1), args.lookback + 1):
        if len(kept) == args.months:
            break
        name = f"{year}-{month:02d}"
        if args.since and not kept and (year, month) <= args.since:
            print(
                f"Rien de plus récent que {args.since[0]}-{args.since[1]:02d} : le modèle publié est à jour", flush=True
            )
            report(new=False)
            if silent and age_in_months(today, args.since) > MAX_AGE_MONTHS:
                print(
                    "::error::Le serveur BTS ne répond pas et les données publiées datent de plus de quatre mois",
                    flush=True,
                )
                return 1
            return 0
        target = args.out / f"{name}.parquet"
        if target.exists():
            print(f"{name} : déjà présent", flush=True)
            kept.append(target)
            continue
        try:
            content = fetch(month_url(year, month))
        except Unreachable:
            silent += 1
            if kept or silent > MAX_AGE_MONTHS:
                raise  # un trou au milieu des mois, ou un serveur vraiment en panne
            print(f"::warning::{name} : le serveur BTS ne répond pas, mois considéré comme non publié", flush=True)
            continue
        if content is None:
            if not kept:
                print(f"{name} : pas encore publié", flush=True)
                continue
            print(f"{name} : introuvable, arrêt", flush=True)
            break
        df = clean(read_bts_zip(content))
        df.to_parquet(target, index=False)
        print(f"{name} : {len(df):,} vols".replace(",", " "), flush=True)
        kept.append(target)
    if len(kept) < args.months:
        print(f"::warning::Seulement {len(kept)} mois récupérés sur {args.months}", flush=True)
    # La fenêtre glisse : les mois trop anciens, revenus avec le cache, ne servent plus à l'entraînement.
    for old in set(args.out.glob("*.parquet")) - set(kept):
        old.unlink()
    report(new=bool(kept))
    return 0 if kept else 1


if __name__ == "__main__":
    raise SystemExit(main())
