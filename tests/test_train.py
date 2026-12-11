import json

import numpy as np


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
