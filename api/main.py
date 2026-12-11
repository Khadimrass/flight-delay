"""API de démonstration : prédiction du risque de retard d'un vol, avec explication.

ARTIFACTS_DIR=artifacts uvicorn api.main:app --reload
"""

from __future__ import annotations

import os
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from flightdelay.model import CARRIER_NAMES, Predictor, UnknownRoute

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

app = FastAPI(title="Flight delay", docs_url="/api/docs", openapi_url="/api/openapi.json")
_rng = np.random.default_rng()


@lru_cache(maxsize=1)
def predictor() -> Predictor:
    return Predictor(Path(os.environ.get("ARTIFACTS_DIR", ROOT / "artifacts")))


class WhatIf(BaseModel):
    carrier: str = Field(min_length=2, max_length=3)
    origin: str = Field(min_length=3, max_length=3)
    dest: str = Field(min_length=3, max_length=3)
    date: date
    dep_time: str = Field(description="HH:MM, heure locale de départ")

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
def random_flight(late: bool | None = None) -> dict:
    p = predictor()
    return p.real_flight(p.random_flight(_rng, late))


@app.get("/api/flights/{flight_id}")
def flight(flight_id: int) -> dict:
    p = predictor()
    if flight_id not in p.flights.index:
        raise HTTPException(404, "Vol introuvable")
    return p.real_flight(flight_id)


@app.post("/api/predict")
def predict(q: WhatIf) -> dict:
    h, m = map(int, q.dep_time.split(":"))
    try:
        result = predictor().what_if(q.carrier, q.origin, q.dest, q.date, h * 60 + m)
    except UnknownRoute as err:
        raise HTTPException(422, str(err)) from err
    result["base_rate"] = predictor().metrics["base_rate_test"]
    return result


@app.get("/api/stats")
def stats() -> dict:
    p = predictor()
    return {"stats": p.stats, "metrics": p.metrics}


if WEB.exists():
    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(WEB / "index.html")
