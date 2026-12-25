import numpy as np
import pandas as pd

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
    df, count = bresil.clean_vra(bresil.read_vra(content()), bresil.airports())
    assert df["carrier"].tolist() == ["TAM", "GLO", "AZU"]
    assert df["late"].fillna(-1).tolist() == [1, 0, -1]  # 15 min = en retard, 14 min = à l'heure, annulé = inconnu
    assert df["arr_min"].tolist() == [510, 30, 490]
    assert df["crs_elapsed"].tolist() == [150, 60, 70]
    assert 880 < df["distance"][0] < 920  # São Paulo-Salvador, en miles
    assert count["hors vols intérieurs réguliers"] == 1
    assert count["retard impossible (erreur de saisie)"] == 1


def test_child_links():
    url = bresil.BASE + "2026/"
    html = '<a href="../">..</a><a href="/dadosabertos/">x</a><a href="10%20-%20Outubro/">10</a>'
    assert bresil.child_links(html, url) == [url + "10%20-%20Outubro/"]


def test_run(tmp_path):
    rng = np.random.default_rng(0)
    files = []
    for month in ("2026-06", "2026-07", "2026-08", "2026-09"):
        rows = []
        for i in range(1500):
            dep = pd.Timestamp(month + "-01") + pd.Timedelta(minutes=int(rng.integers(0, 28 * 1440)))
            wait = int(rng.integers(0, 12) + (25 if rng.random() < dep.hour / 40 else 0))
            arr = dep + pd.Timedelta(minutes=70)
            real = [str(t + pd.Timedelta(minutes=wait)) for t in (dep, arr)]
            rows.append(f"GLO;{i};0;N;SBSP;SBRJ;{dep};{real[0]};{arr};{real[1]};REALIZADO;N/A")
        f = tmp_path / f"VRA_{month.replace('-', '_')}.csv"
        f.write_bytes(content(rows))
        files.append(f)
    report = bresil.run(files, tmp_path / "out", tests=2)
    assert [m["months"]["test"] for m in report["essais"]] == ["2026-09", "2026-08"]
    assert report["essais"][0]["model"]["roc_auc"] > 0.6
    assert "Essai Brésil" in (tmp_path / "out/rapport.md").read_text()
