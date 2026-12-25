import json
import shutil
from datetime import date

import numpy as np
import pandas as pd

from flightdelay.model import Predictor


def test_artifacts_written(artifacts):
    for name in ("model.txt", "calibration.json", "metrics.json", "stats.json", "meta.json", "flights.parquet"):
        assert (artifacts / name).exists(), name
    assert (artifacts / "lookups" / "route.parquet").exists()


def test_time_split_and_quality(artifacts):
    m = json.loads((artifacts / "metrics.json").read_text())
    assert m["months"] == {"train": ["2026-01", "2026-02"], "valid": "2026-03", "test": "2026-04"}
    assert m["model"]["roc_auc"] > 0.65  # les règles des données factices sont retrouvées
    assert m["top10_late_rate"] > m["base_rate_test"]


def test_calibration_is_monotone(artifacts):
    cal = json.loads((artifacts / "calibration.json").read_text())
    assert np.all(np.diff(cal["y"]) >= 0)


def test_older_model_still_gets_local_arrival(artifacts, tmp_path):
    """Les modèles déjà publiés n'ont pas le décalage horaire : il est retrouvé dans les vols du mois de démo."""
    old = tmp_path / "ancien"
    shutil.copytree(artifacts, old)
    route = pd.read_parquet(old / "lookups" / "route.parquet")
    route.drop(columns="shift").to_parquet(old / "lookups" / "route.parquet", index=False)
    r = route.iloc[0]
    want, got = (Predictor(f).what_if("DL", r["origin"], r["dest"], date(2026, 12, 1), 600) for f in (artifacts, old))
    assert want["flight"]["arr"] == got["flight"]["arr"]
