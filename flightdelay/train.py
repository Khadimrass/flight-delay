"""Entraîne et évalue le modèle, puis écrit tout ce dont l'API a besoin dans un dossier d'artefacts.

    python -m flightdelay.train --data data/clean --out artifacts

Découpage dans le temps (jamais au hasard) : le dernier mois sert de test, l'avant-dernier de validation
(arrêt de l'entraînement et calibration des probabilités), les mois précédents d'entraînement.
Avec 25 mois, le même mois de l'année précédente fait partie de l'entraînement : la variable « mois »
(saisonnalité) a toujours été vue.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from .data import load_months
from .features import CATEGORICAL, FEATURES, add_features, to_matrix, typical_lookups

PARAMS = {
    "objective": "binary",
    "metric": "auc",
    "learning_rate": 0.05,
    "num_leaves": 127,
    "min_data_in_leaf": 300,
    "feature_fraction": 0.85,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "cat_smooth": 50,
    "cat_l2": 10,
    "max_cat_to_onehot": 4,
    "verbose": -1,
    "seed": 42,
}

CAUSES = {
    "delay_carrier": "Compagnie",
    "delay_weather": "Météo extrême",
    "delay_nas": "Contrôle aérien et trafic",
    "delay_security": "Sûreté",
    "delay_late_aircraft": "Avion arrivé en retard",
}

# Colonnes gardées pour la démo (recherche d'un vol réel du mois de test)
DEMO_COLUMNS = [
    "flight_date", "carrier", "flight_number", "tail", "origin", "origin_city", "dest", "dest_city",
    "dep_min", "arr_min", "cancelled", "dep_delay", "arr_delay", "late", *CAUSES,
]  # fmt: skip


def split_by_month(
    df: pd.DataFrame, valid_months: int = 1
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    months = sorted(df["flight_date"].dt.strftime("%Y-%m").unique())
    if len(months) < 2 + valid_months:
        raise ValueError(f"Il faut au moins {2 + valid_months} mois de données (entraînement, validation, test).")
    key = df["flight_date"].dt.strftime("%Y-%m")
    first_valid = -1 - valid_months
    return (
        df[key.isin(months[:first_valid])],
        df[key.isin(months[first_valid:-1])],
        df[key == months[-1]],
        months,
    )


def baseline_rates(train: pd.DataFrame, other: pd.DataFrame) -> np.ndarray:
    """Référence simple : le taux de retard historique de la compagnie à cette heure de départ."""
    rates = train.groupby(["carrier", "dep_hour"], observed=True)["late"].mean()
    keys = pd.MultiIndex.from_frame(other[["carrier", "dep_hour"]])
    return rates.reindex(keys).fillna(train["late"].mean()).to_numpy()


def scores(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {
        "roc_auc": round(float(roc_auc_score(y, p)), 4),
        "pr_auc": round(float(average_precision_score(y, p)), 4),
        "brier": round(float(brier_score_loss(y, p)), 4),
        "log_loss": round(float(log_loss(y, p)), 4),
    }


def reliability(y: np.ndarray, p: np.ndarray, bins: int = 10) -> list[dict[str, float]]:
    """Par tranche de 10 % des vols (classés par risque prédit) : risque moyen prédit et taux réel."""
    order = np.argsort(p)
    out = []
    for chunk in np.array_split(order, bins):
        out.append(
            {
                "predicted": round(float(p[chunk].mean()), 4),
                "observed": round(float(y[chunk].mean()), 4),
                "n": int(len(chunk)),
            }
        )
    return out


def group_stats(df: pd.DataFrame, by: str) -> list[dict]:
    g = df.groupby(by, observed=True).agg(
        flights=("late", "size"), observed=("late", "mean"), predicted=("risk", "mean")
    )
    g = g[g["flights"] >= 50]
    keys = [int(k) if isinstance(k, (int, float, np.integer, np.floating)) else str(k) for k in g.index]
    return [
        {by: k, "flights": int(n), "observed": round(float(o), 4), "predicted": round(float(p), 4)}
        for k, n, o, p in zip(keys, g["flights"], g["observed"], g["predicted"], strict=True)
    ]


def train(
    data_dir: Path,
    out: Path,
    max_train_rows: int = 6_000_000,
    num_rounds: int = 3000,
    country: str = "us",
    holidays: pd.DatetimeIndex | None = None,
    valid_months: int = 1,
    refit: bool = False,
) -> dict:
    """Entraîne, évalue et écrit les artefacts.

    `valid_months` : nombre de mois qui servent à arrêter l'entraînement et à calibrer les probabilités.
    `refit` : une fois la calibration faite, réentraîne sur tous les mois avant le test, avec le même nombre d'arbres.
    """
    out.mkdir(parents=True, exist_ok=True)
    df = add_features(load_months(data_dir), holidays)
    train_df, valid_df, test_df, months = split_by_month(df, valid_months)
    fit, val, tst = (d[d["late"].notna()] for d in (train_df, valid_df, test_df))
    if len(fit) > max_train_rows:
        fit = fit.sample(max_train_rows, random_state=42)

    categories = {c: sorted(fit[c].astype("string").dropna().unique().tolist()) for c in CATEGORICAL}
    Xf, Xv, Xt = (to_matrix(d, categories) for d in (fit, val, tst))
    yf, yv, yt = (d["late"].to_numpy(dtype=np.int8) for d in (fit, val, tst))

    booster = lgb.train(
        PARAMS,
        lgb.Dataset(Xf, yf, categorical_feature=CATEGORICAL, free_raw_data=False),
        num_boost_round=num_rounds,
        valid_sets=[lgb.Dataset(Xv, yv, categorical_feature=CATEGORICAL)],
        callbacks=[lgb.early_stopping(100, verbose=False), lgb.log_evaluation(200)],
    )
    raw_val = booster.predict(Xv, num_iteration=booster.best_iteration)
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(raw_val, yv)
    rounds = booster.best_iteration
    if refit:
        every = pd.concat([fit, val])
        fit = every.sample(max_train_rows, random_state=42) if len(every) > max_train_rows else every
        final = lgb.Dataset(
            to_matrix(fit, categories), fit["late"].to_numpy(dtype=np.int8), categorical_feature=CATEGORICAL
        )
        booster = lgb.train(PARAMS, final, num_boost_round=rounds)
    p_test = iso.predict(booster.predict(Xt, num_iteration=rounds))
    p_base = baseline_rates(fit, tst)

    order = np.argsort(-p_test)
    top10 = order[: max(1, len(order) // 10)]
    metrics = {
        "months": {
            "train": months[: -1 - valid_months],
            "valid": months[-2] if valid_months == 1 else f"{months[-1 - valid_months]}/{months[-2]}",
            "test": months[-1],
        },
        "rows": {"train": int(len(fit)), "valid": int(len(val)), "test": int(len(tst))},
        "base_rate_test": round(float(yt.mean()), 4),
        "model": scores(yt, p_test),
        "baseline_carrier_hour": scores(yt, p_base),
        "top10_late_rate": round(float(yt[top10].mean()), 4),
        "best_iteration": int(rounds),
        "reliability": reliability(yt, p_test),
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }

    gain = booster.feature_importance("gain")
    importance = sorted(
        ({"feature": f, "gain_share": round(float(g / gain.sum()), 4)} for f, g in zip(FEATURES, gain, strict=True)),
        key=lambda x: -x["gain_share"],
    )

    # Mois de test enrichi des prédictions : base de la démo et des statistiques
    demo = test_df.copy()
    demo["risk"] = np.nan
    has = demo["late"].notna()
    demo.loc[has, "risk"] = p_test
    demo_cols = DEMO_COLUMNS + [f for f in FEATURES if f not in DEMO_COLUMNS] + ["risk"]
    demo[demo_cols].to_parquet(out / "flights.parquet", index=False, compression="zstd")

    scored = demo[has]
    delayed = demo[has & (demo["late"] == 1)]
    cause_minutes = {label: float(delayed[col].fillna(0).sum()) for col, label in CAUSES.items()}
    total = sum(cause_minutes.values()) or 1.0
    stats = {
        "month": months[-1],
        "flights": int(len(demo)),
        "cancelled_rate": round(float(demo["cancelled"].mean()), 4),
        "late_rate": round(float(scored["late"].mean()), 4),
        "by_hour": group_stats(scored, "dep_hour"),
        "by_dow": group_stats(scored, "dow"),
        "by_carrier": group_stats(scored, "carrier"),
        "causes": [
            {"cause": k, "share": round(v / total, 4)} for k, v in sorted(cause_minutes.items(), key=lambda x: -x[1])
        ],
        "importance": importance,
    }

    lookups_dir = out / "lookups"
    lookups_dir.mkdir(exist_ok=True)
    recent = df[df["flight_date"].dt.strftime("%Y-%m").isin(months[-3:])]
    for name, table in typical_lookups(recent).items():
        table.to_parquet(lookups_dir / f"{name}.parquet", index=False)
    airports = (
        recent.groupby(["origin", "origin_city"], observed=True).size().rename("flights").reset_index()
        .sort_values("flights", ascending=False).drop_duplicates("origin")
        .rename(columns={"origin": "code", "origin_city": "city"})
    )  # fmt: skip
    airports.to_parquet(lookups_dir / "airports.parquet", index=False)

    booster.save_model(out / "model.txt", num_iteration=rounds)
    (out / "calibration.json").write_text(
        json.dumps({"x": iso.X_thresholds_.tolist(), "y": iso.y_thresholds_.tolist()})
    )
    meta = {
        "country": country,
        "features": FEATURES,
        "categorical": CATEGORICAL,
        "categories": categories,
        "months": metrics["months"],
    }
    if holidays is not None:
        meta["holidays"] = [d.strftime("%Y-%m-%d") for d in holidays]
    for name, payload in (("metrics", metrics), ("stats", stats), ("meta", meta)):
        (out / f"{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1))
    return metrics


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/clean"))
    ap.add_argument("--out", type=Path, default=Path("artifacts"))
    ap.add_argument("--max-train-rows", type=int, default=6_000_000)
    args = ap.parse_args(argv)
    m = train(args.data, args.out, args.max_train_rows)
    print(
        json.dumps(
            {
                k: m[k]
                for k in ("months", "rows", "base_rate_test", "model", "baseline_carrier_hour", "top10_late_rate")
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
