import io
import zipfile
from datetime import date

import numpy as np
import pandas as pd
import pytest

from flightdelay.data import clean, hhmm_to_minutes, month_url, previous_months, read_bts_zip
from flightdelay.synthetic import as_bts_zip


def test_hhmm_to_minutes():
    assert hhmm_to_minutes(pd.Series([0, 5, 1435, 2400])).tolist() == [0, 5, 875, 1439]


def test_previous_months_crosses_year():
    assert previous_months(date(2026, 2, 1), 3) == [(2026, 1), (2025, 12), (2025, 11)]


def test_month_url():
    assert month_url(2026, 9).endswith("On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2026_9.zip")


def test_read_bts_zip_keeps_and_renames_columns(raw):
    df = read_bts_zip(as_bts_zip(raw, 2026, 2))
    assert {"carrier", "origin", "dest", "arr_delay", "tail"} <= set(df.columns)
    assert "Unused_Column" not in df.columns and "Year" not in df.columns
    assert (pd.to_datetime(df["flight_date"]).dt.month == 2).all()


def test_read_bts_zip_reports_missing_columns():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.csv", "FlightDate,Origin\n2026-01-01,ATL\n")
    with pytest.raises(ValueError, match="Colonnes absentes"):
        read_bts_zip(buf.getvalue())


def test_clean_target_and_exclusions(raw):
    base = read_bts_zip(as_bts_zip(raw, 2026, 1)).head(4).copy()
    base["arr_delay"] = [14.0, 15.0, np.nan, 40.0]
    base["cancelled"] = [0.0, 0.0, 1.0, 0.0]
    base["diverted"] = [0.0, 0.0, 0.0, 1.0]
    out = clean(base)
    assert len(out) == 3  # le vol dérouté est retiré
    assert out["late"].iloc[0] == 0 and out["late"].iloc[1] == 1  # 15 minutes = en retard
    assert np.isnan(out["late"].iloc[2]) and out["cancelled"].iloc[2]
