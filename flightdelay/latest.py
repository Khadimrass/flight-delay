"""Récupère le dernier modèle publié par le workflow « Données et modèle », au démarrage de l'API.

L'image Docker contient déjà un modèle : il sert de secours si la release est injoignable. Ainsi, le site suit les mises
à jour mensuelles sans redéploiement (sur Render gratuit, il redémarre à chaque réveil).
"""

from __future__ import annotations

import json
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ARCHIVE = "model-artifacts.tar.gz"


def _open(url: str, timeout: float):
    return urllib.request.urlopen(url, timeout=timeout)  # noqa: S310 (adresse fixée par le déploiement)


def trained_at(folder: Path) -> str:
    """Date d'entraînement (ISO, UTC) : deux dates se comparent comme du texte."""
    try:
        return json.loads((folder / "metrics.json").read_text())["trained_at"]
    except (OSError, ValueError, KeyError):
        return ""


def newer_artifacts(local: Path, release_url: str) -> Path | None:
    """Le dossier d'un modèle plus récent que `local`, ou None s'il n'y en a pas ou si la release est injoignable."""
    try:
        with _open(f"{release_url}/metrics.json", timeout=5) as r:
            published = json.load(r)["trained_at"]
        if published <= trained_at(local):
            return None
        folder = Path(tempfile.mkdtemp(prefix="modele-"))
        with _open(f"{release_url}/{ARCHIVE}", timeout=30) as r, tarfile.open(fileobj=r, mode="r|gz") as tar:
            tar.extractall(folder, filter="data")
        print(f"Modèle du {published} téléchargé", flush=True)
        return folder
    except (OSError, ValueError, KeyError, tarfile.TarError) as err:
        print(f"Dernier modèle injoignable ({err}) : modèle de l'image gardé", flush=True)
        return None
