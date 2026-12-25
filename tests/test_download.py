from datetime import date

import httpx
import pytest

from flightdelay import download
from flightdelay.synthetic import as_bts_zip

TODAY = date(2026, 12, 14)


@pytest.fixture
def server(monkeypatch, raw, tmp_path):
    """Un faux serveur BTS : `published` donne les mois en ligne, `mute` ceux où la connexion est coupée."""
    state = {"published": set(), "mute": set(), "asked": []}

    def get(url, **_):
        year, month = map(int, url.removesuffix(".zip").rsplit("_", 2)[-2:])
        state["asked"].append((year, month))
        if (year, month) in state["mute"]:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        if (year, month) in state["published"]:
            return httpx.Response(200, content=as_bts_zip(raw, year, month))
        return httpx.Response(404)

    monkeypatch.setattr(download.httpx, "get", get)
    monkeypatch.setattr(download.time, "sleep", lambda _: None)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    state["output"] = lambda: (tmp_path / "output").read_text() if (tmp_path / "output").exists() else ""
    return state


def run(tmp_path, *args):
    return download.main(["--out", str(tmp_path / "clean"), *args], today=TODAY)


def files(tmp_path):
    return sorted(p.stem for p in (tmp_path / "clean").glob("*.parquet"))


def test_connection_cut_on_recent_months_uses_the_older_ones(server, tmp_path):
    # Le 14 décembre 2026 : la connexion est coupée pour novembre, et tout le workflow s'arrêtait.
    server["mute"] = {(2026, 11), (2026, 10)}
    server["published"] = {(2026, 9), (2026, 8)}
    assert run(tmp_path, "--months", "2") == 0
    assert files(tmp_path) == ["2026-08", "2026-09"]
    assert "new=true" in server["output"]()


def test_nothing_new_stops_without_downloading(server, tmp_path):
    server["published"] = {(2026, 9), (2026, 8)}
    assert run(tmp_path, "--months", "2", "--since", "2026-09") == 0
    assert files(tmp_path) == []
    assert server["asked"] == [(2026, 11), (2026, 10)]
    assert "new=false" in server["output"]()


def test_new_month_downloads_the_whole_window_and_drops_old_files(server, tmp_path):
    server["published"] = {(2026, 10), (2026, 9), (2026, 8)}
    (tmp_path / "clean").mkdir()
    (tmp_path / "clean" / "2024-01.parquet").touch()
    assert run(tmp_path, "--months", "3", "--since", "2026-09") == 0
    assert files(tmp_path) == ["2026-08", "2026-09", "2026-10"]
    assert "new=true" in server["output"]()


def test_gap_in_the_middle_is_an_error(server, tmp_path):
    server["published"] = {(2026, 9), (2026, 7)}
    server["mute"] = {(2026, 8)}
    with pytest.raises(download.Unreachable):
        run(tmp_path, "--months", "3")


def test_server_down_with_stale_data_fails(server, tmp_path):
    server["mute"] = {(2026, m) for m in range(1, 13)}
    assert run(tmp_path, "--since", "2026-09") == 0  # retard normal
    assert run(tmp_path, "--since", "2026-07") == 1  # données trop anciennes : il faut le savoir
    with pytest.raises(download.Unreachable):
        run(tmp_path)
