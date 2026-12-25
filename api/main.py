"""API de démonstration : prédiction du risque de retard d'un vol, avec explication.

ARTIFACTS_DIR=artifacts uvicorn api.main:app --reload
"""

from __future__ import annotations

import os
import re
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from flightdelay.latest import newer_artifacts
from flightdelay.model import CARRIER_NAMES, Predictor, UnknownRoute

ROOT = Path(__file__).resolve().parent.parent
# Front React construit (frontend/dist) ; dossier modifiable pour l'image Docker
WEB = Path(os.environ.get("WEB_DIR", ROOT / "frontend" / "dist"))
Lang = Literal["fr", "en"]

_rng = np.random.default_rng()


@lru_cache(maxsize=1)
def predictor() -> Predictor:
    """Le dernier modèle publié (MODEL_RELEASE_URL), sinon celui de ARTIFACTS_DIR."""
    local = Path(os.environ.get("ARTIFACTS_DIR", ROOT / "artifacts"))
    release = os.environ.get("MODEL_RELEASE_URL")
    if release and (newer := newer_artifacts(local, release)):
        try:
            return Predictor(newer)
        except Exception as err:  # modèle publié par une autre version du code : le site doit rester en ligne
            print(f"Modèle publié illisible ({err!r}) : modèle de l'image gardé", flush=True)
    return Predictor(local)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Charge le modèle avant la première visite : un seul téléchargement, même si plusieurs requêtes arrivent ensemble."""
    try:
        predictor()
    except FileNotFoundError as err:
        print(f"Pas de modèle au démarrage : {err}", flush=True)
    yield


app = FastAPI(title="Flight delay", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)


class WhatIf(BaseModel):
    carrier: str = Field(min_length=2, max_length=3)
    origin: str = Field(min_length=3, max_length=3)
    dest: str = Field(min_length=3, max_length=3)
    date: date
    dep_time: str = Field(description="HH:MM, heure locale de départ")
    lang: Lang = "fr"

    @field_validator("dep_time")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v):
            raise ValueError("Heure au format HH:MM attendue")
        return v


@app.get("/api/health")
def health() -> dict:
    p = predictor()
    return {"ok": True, "test_month": p.metrics["months"]["test"], "flights": int(len(p.flights))}


@app.get("/api/meta")
def meta() -> dict:
    p = predictor()
    airports = p.lookups["airports"]
    carriers = [{"code": c, "name": CARRIER_NAMES.get(c, c)} for c in p.categories["carrier"]]
    dates = p.flights["flight_date"]
    m = p.metrics
    return {
        "months": m["months"],
        "test_dates": {"min": dates.min().strftime("%Y-%m-%d"), "max": dates.max().strftime("%Y-%m-%d")},
        "carriers": sorted(carriers, key=lambda c: c["name"]),
        "airports": [{"code": r.code, "city": r.city, "flights": int(r.flights)} for r in airports.itertuples()],
        "metrics": {k: m[k] for k in ("rows", "base_rate_test", "model", "baseline_carrier_hour", "top10_late_rate")},
    }


@app.get("/api/flights")
def flights(
    date: str = Query(pattern=r"^\d{4}-\d{2}-\d{2}$"),
    carrier: str | None = None,
    number: int | None = None,
    origin: str | None = None,
    dest: str | None = None,
) -> dict:
    p = predictor()
    found = p.search(date, carrier, number, origin, dest)
    return {"flights": [p.flight_card(r) for _, r in found.iterrows()], "count": int(len(found))}


@app.get("/api/flights/random")
def random_flight(late: bool | None = None, lang: Lang = "fr") -> dict:
    p = predictor()
    return p.real_flight(p.random_flight(_rng, late), lang=lang)


@app.get("/api/flights/{flight_id}")
def flight(flight_id: int, lang: Lang = "fr") -> dict:
    p = predictor()
    if flight_id not in p.flights.index:
        raise HTTPException(404, "Vol introuvable")
    return p.real_flight(flight_id, lang=lang)


@app.post("/api/predict")
def predict(q: WhatIf) -> dict:
    h, m = map(int, q.dep_time.split(":"))
    try:
        result = predictor().what_if(q.carrier, q.origin, q.dest, q.date, h * 60 + m, lang=q.lang, by_hour=True)
    except UnknownRoute as err:
        raise HTTPException(422, str(err)) from err
    result["base_rate"] = predictor().metrics["base_rate_test"]
    return result


@app.get("/api/map")
def map_data() -> dict:
    p = predictor()
    return {
        "month": p.metrics["months"]["test"],
        "base_rate": p.metrics["base_rate_test"],
        "airports": p.map_airports,
        "routes": p.map_routes,
    }


@app.get("/api/airports/{code}")
def airport(code: str) -> dict:
    p = predictor()
    try:
        data = p.airport(code)
    except UnknownRoute as err:
        raise HTTPException(404, str(err)) from err
    data["base_rate"] = p.metrics["base_rate_test"]
    data["month"] = p.metrics["months"]["test"]
    return data


@app.get("/api/stats")
def stats() -> dict:
    p = predictor()
    return {"stats": p.stats, "metrics": p.metrics}


if (WEB / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        """Fichiers du front, et index.html pour toutes les autres adresses (routage côté navigateur)."""
        if path.startswith("api/"):
            raise HTTPException(404, "Route inconnue")
        file = (WEB / path).resolve()
        if path and file.is_file() and WEB.resolve() in file.parents:
            return FileResponse(file)
        return FileResponse(WEB / "index.html")
