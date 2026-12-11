from pathlib import Path

import pytest

from flightdelay.data import clean, read_bts_zip
from flightdelay.synthetic import as_bts_zip, generate
from flightdelay.train import train


@pytest.fixture(scope="session")
def raw():
    return generate(months=(1, 2, 3, 4), tails=60, seed=1)


@pytest.fixture(scope="session")
def artifacts(raw, tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("fd")
    data = base / "clean"
    data.mkdir()
    for m in (1, 2, 3, 4):
        clean(read_bts_zip(as_bts_zip(raw, 2026, m))).to_parquet(data / f"2026-{m:02d}.parquet", index=False)
    out = base / "artifacts"
    train(data, out, num_rounds=300)
    return out
