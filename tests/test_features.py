import pandas as pd

from flightdelay.features import add_features, holiday_distance


def _flights():
    return pd.DataFrame({
        "flight_date": pd.to_datetime(["2026-07-06"] * 4 + ["2026-07-04"]),
        "carrier": ["AA", "AA", "AA", "DL", "DL"],
        "tail": ["N1", "N1", "N1", pd.NA, "N2"],
        "origin": ["ORD", "JFK", "ORD", "ORD", "ATL"],
        "dest": ["JFK", "ORD", "MIA", "BOS", "ORD"],
        "dep_min": [8 * 60, 12 * 60, 17 * 60 + 30, 8 * 60 + 15, 9 * 60],
        "arr_min": [11 * 60, 14 * 60, 21 * 60, 10 * 60, 11 * 60],
    })  # fmt: skip


def test_aircraft_day_and_traffic():
    f = add_features(_flights())
    assert f["tail_leg"].tolist()[:3] == [1, 2, 3]
    assert f["tail_legs_day"].iloc[0] == 3
    assert pd.isna(f["tail_leg"].iloc[3])  # immatriculation inconnue
    assert f["origin_hour_deps"].iloc[0] == 2  # deux départs d'ORD entre 8 h et 9 h le 6 juillet
    assert f["origin_day_deps"].iloc[0] == 3
    assert f["dow"].iloc[0] == 0  # 6 juillet 2026 : lundi


def test_holiday_distance():
    d = holiday_distance(pd.Series(pd.to_datetime(["2026-07-03", "2026-07-06", "2026-08-20"])))
    # 4 juillet 2026 tombe un samedi : férié observé le vendredi 3
    assert d.tolist() == [0, 3, 10]
