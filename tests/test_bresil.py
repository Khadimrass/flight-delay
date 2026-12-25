import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from flightdelay import bresil

HEAD = (
    "ICAO Empresa Aérea;Número Voo;Código Autorização (DI);Código Tipo Linha;ICAO Aeródromo Origem;"
    "ICAO Aeródromo Destino;Partida Prevista;Partida Real;Chegada Prevista;Chegada Real;Situação Voo;"
    "Código Justificativa"
)
ROWS = [
    "TAM;3050;0;N;SBGR;SBSV;2026-10-01 06:00:00;2026-10-01 06:20:00;2026-10-01 08:30:00;2026-10-01 08:45:00;REALIZADO;N/A",
    "GLO;1200;0;N;SBSP;SBRJ;01/10/2026 23:30;01/10/2026 23:31;02/10/2026 00:30;02/10/2026 00:44;REALIZADO;N/A",
    "AZU;4001;0;N;SBKP;SBCF;2026-10-01 07:00:00;null;2026-10-01 08:10:00;null;CANCELADO;N/A",
    "TAM;8000;0;I;SBGR;KMIA;2026-10-01 07:00:00;2026-10-01 07:00:00;2026-10-01 15:00:00;2026-10-01 15:00:00;REALIZADO;N/A",
    "TAM;3051;0;N;SBGR;SBSV;2026-10-01 06:00:00;2026-10-04 06:20:00;2026-10-01 08:30:00;2026-10-04 08:45:00;REALIZADO;N/A",
]


def content(rows=ROWS) -> bytes:
    return ("\ufeffAtualizado em: 2026-11-28\r\n" + "\r\n".join([HEAD, *rows])).encode("utf-8")


def test_clean_vra():
    df, count, unknown = bresil.clean_vra(bresil.read_vra(content()), bresil.airports())
    assert df["carrier"].tolist() == ["TAM", "GLO", "AZU"]
    assert df["origin"].tolist() == ["GRU", "CGH", "VCP"]  # codes IATA, pas OACI
    assert df["late"].fillna(-1).tolist() == [1, 0, -1]  # 15 min = en retard, 14 min = à l'heure, annulé = inconnu
    assert df["arr_min"].tolist() == [510, 30, 490]
    assert df["crs_elapsed"].tolist() == [150, 60, 70]
    assert 880 < df["distance"][0] < 920  # São Paulo-Salvador, en miles
    assert unknown.empty
    assert count["hors vols intérieurs réguliers"] == 1
    assert count["retard impossible (erreur de saisie)"] == 1


def test_child_links():
    url = bresil.BASE + "2026/"
    html = '<a href="../">..</a><a href="/dadosabertos/">x</a><a href="10%20-%20Outubro/">10</a>'
    assert bresil.child_links(html, url) == [url + "10%20-%20Outubro/"]


def test_local_times():
    """São Paulo-Manaus : 10 h → 14 h à Brasília, donc 13 h à l'horloge de Manaus."""
    row = "AZU;1;0;N;SBGR;SBEG;{0} 10:00:00;{0} 10:00:00;{0} 14:00:00;{0} 14:00:00;REALIZADO;N/A".format("2026-10-01")
    back = "AZU;2;0;N;SBEG;SBGR;{0} 00:30:00;{0} 00:30:00;{0} 04:30:00;{0} 04:30:00;REALIZADO;N/A".format("2026-10-02")
    df, _, _ = bresil.clean_vra(bresil.read_vra(content([row, back])), bresil.airports())
    assert df["dep_min"].tolist() == [600, 23 * 60 + 30] and df["arr_min"].tolist() == [13 * 60, 270]
    assert df["crs_elapsed"].tolist() == [240, 240]
    assert df["flight_date"].dt.day.tolist() == [1, 1]  # parti la veille au soir, à l'heure de Manaus


ROUTES = [
    ("SBSP", "SBRJ", 60),
    ("SBRJ", "SBSP", 60),
    ("SBGR", "SBEG", 240),
    ("SBEG", "SBGR", 235),
    ("SBKP", "SBCF", 75),
]


@pytest.fixture(scope="module")
def br_artifacts(tmp_path_factory):
    base, rng, files = tmp_path_factory.mktemp("br"), np.random.default_rng(0), []
    for month in ("2026-05", "2026-06", "2026-07", "2026-08", "2026-09"):
        rows = []
        for i in range(2500):
            a, b, length = ROUTES[i % len(ROUTES)]
            dep = pd.Timestamp(month + "-01") + pd.Timedelta(minutes=int(rng.integers(0, 28 * 1440)))
            wait = int(rng.integers(0, 12) + (25 if rng.random() < dep.hour / 40 else 0))
            arr = dep + pd.Timedelta(minutes=length)
            real = [str(t + pd.Timedelta(minutes=wait)) for t in (dep, arr)]
            rows.append(f"{'GLO' if i % 2 else 'TAM'};{i};0;N;{a};{b};{dep};{real[0]};{arr};{real[1]};REALIZADO;N/A")
        f = base / f"VRA_{month.replace('-', '_')}.csv"
        f.write_bytes(content(rows))
        files.append(f)
    months, _ = bresil.prepare(files, base / "clean")
    metrics = bresil.train(
        base / "clean", base / "out", country="br", holidays=bresil.holiday_calendar(months), valid_months=2, refit=True
    )
    assert metrics["months"]["valid"] == "2026-07/2026-08" and metrics["model"]["roc_auc"] > 0.6
    assert abs(bresil.announced(metrics) - metrics["base_rate_test"]) < 0.05
    return base / "out"


def test_two_countries(br_artifacts, artifacts, monkeypatch):
    from api.main import app, predictor

    monkeypatch.setenv("ARTIFACTS_DIR", str(artifacts))
    monkeypatch.setenv("ARTIFACTS_DIR_BR", str(br_artifacts))
    predictor.cache_clear()
    with TestClient(app) as client:
        assert client.get("/api/countries").json() == {"countries": ["us", "br"]}
        codes = {a["code"] for a in client.get("/api/map", params={"country": "br"}).json()["airports"]}
        assert codes == {"CGH", "SDU", "GRU", "MAO", "VCP"}
        assert "ORD" in {a["code"] for a in client.get("/api/map").json()["airports"]}
        assert client.get("/api/airports/gru", params={"country": "br"}).json()["city"] == "São Paulo, SP"
        body = {
            "country": "br",
            "carrier": "TAM",
            "origin": "GRU",
            "dest": "MAO",
            "date": "2027-09-07",
            "dep_time": "10:00",
        }
        r = client.post("/api/predict", json=body).json()
        assert r["flight"]["arr"] == "13:00" and r["flight"]["carrier_name"] == "LATAM"
        assert "aircraft_day" not in {f["key"] for f in r["factors"]}
        assert predictor("br").holiday_days(pd.Timestamp("2027-09-07").date()) == 0  # fête nationale du Brésil
    predictor.cache_clear()


def test_country_without_model(artifacts, br_artifacts, tmp_path, monkeypatch):
    from api.main import app, predictor

    monkeypatch.setenv("ARTIFACTS_DIR", str(artifacts))
    monkeypatch.setenv("ARTIFACTS_DIR_BR", str(tmp_path / "rien"))
    predictor.cache_clear()
    with TestClient(app) as client:
        assert client.get("/api/countries").json() == {"countries": ["us"]}
        assert client.get("/api/map", params={"country": "br"}).status_code == 503
        assert client.get("/api/map").status_code == 200
        # Le modèle est publié pendant que le site tourne : proposé au prochain essai
        monkeypatch.setenv("ARTIFACTS_DIR_BR", str(br_artifacts))
        assert client.get("/api/countries").json() == {"countries": ["us"]}
        app.state.retry_at = 0
        assert client.get("/api/countries").json() == {"countries": ["us", "br"]}
    predictor.cache_clear()


def test_nothing_new(tmp_path, monkeypatch):
    f = tmp_path / "VRA_2026_10.csv"
    monkeypatch.setattr(bresil, "download", lambda raw, months: [f])
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "sortie"))
    assert bresil.main(["--since", "2026-10", "--out", str(tmp_path / "out")]) == 0
    assert (tmp_path / "sortie").read_text() == "new=false\n" and not (tmp_path / "out").exists()


def test_renamed_airport():
    row = "AZU;1;0;N;SBKP;SBSI;{0} 10:00:00;{0} 10:00:00;{0} 12:20:00;{0} 12:20:00;REALIZADO;N/A".format("2026-10-01")
    df, _, unknown = bresil.clean_vra(bresil.read_vra(content([row])), bresil.airports())
    assert df["dest"].tolist() == ["OPS"] and unknown.empty  # Sinop
    assert bresil.misplaced(df) == {}
    assert bresil.misplaced(df.assign(distance=5.0)) == {"OPS": 4, "VCP": 4}
