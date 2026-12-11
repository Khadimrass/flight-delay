import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(artifacts, monkeypatch_module):
    monkeypatch_module.setenv("ARTIFACTS_DIR", str(artifacts))
    from api.main import app, predictor

    predictor.cache_clear()
    return TestClient(app)


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def test_meta(client):
    r = client.get("/api/meta").json()
    assert r["months"]["test"] == "2026-04"
    assert any(c["code"] == "DL" and c["name"] == "Delta Air Lines" for c in r["carriers"])
    assert r["test_dates"]["min"].startswith("2026-04")


def test_search_and_detail(client):
    found = client.get("/api/flights", params={"date": "2026-04-10", "origin": "ORD"}).json()
    assert found["count"] > 0 and all(f["origin"] == "ORD" for f in found["flights"])
    detail = client.get(f"/api/flights/{found['flights'][0]['id']}").json()
    assert 0 <= detail["risk"] <= 1
    assert detail["factors"] and {"label", "value", "effect"} <= set(detail["factors"][0])
    assert "late" in detail["outcome"]


def test_random_late_flight(client):
    r = client.get("/api/flights/random", params={"late": True}).json()
    assert r["outcome"]["late"] is True


def test_unknown_flight(client):
    assert client.get("/api/flights/99999999").status_code == 404


def test_what_if(client):
    body = {"carrier": "B6", "origin": "ORD", "dest": "JFK", "date": "2026-12-23", "dep_time": "19:10"}
    r = client.post("/api/predict", json=body)
    assert r.status_code == 200, r.text
    evening = r.json()["risk"]
    morning = client.post("/api/predict", json={**body, "dep_time": "06:05"}).json()["risk"]
    assert evening > morning  # le soir est plus risqué dans les données factices


def test_what_if_errors(client):
    bad_route = {"carrier": "B6", "origin": "ORD", "dest": "XXX", "date": "2026-12-23", "dep_time": "19:10"}
    assert client.post("/api/predict", json=bad_route).status_code == 422
    bad_time = {**bad_route, "dest": "JFK", "dep_time": "25:00"}
    assert client.post("/api/predict", json=bad_time).status_code == 422


def test_stats(client):
    s = client.get("/api/stats").json()
    assert s["stats"]["by_hour"] and s["metrics"]["reliability"]
