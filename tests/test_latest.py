import io
import json
import shutil
import tarfile

import pytest

from flightdelay import latest


@pytest.fixture
def release(artifacts, tmp_path, monkeypatch):
    """Une release GitHub factice, plus récente d'un an que le modèle local."""
    remote = tmp_path / "remote"
    shutil.copytree(artifacts, remote)
    metrics = json.loads((remote / "metrics.json").read_text())
    metrics["trained_at"] = "2099-01-01T00:00:00+00:00"
    (remote / "metrics.json").write_text(json.dumps(metrics))
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(remote, arcname=".")
    files = {"metrics.json": (remote / "metrics.json").read_bytes(), latest.ARCHIVE: buf.getvalue()}

    def fake_open(url, timeout):
        name = url.rsplit("/", 1)[1]
        if name not in files:
            raise OSError("404")
        return io.BytesIO(files[name])

    monkeypatch.setattr(latest, "_open", fake_open)
    return files


def test_newer_model_is_downloaded(artifacts, release):
    folder = latest.newer_artifacts(artifacts, "https://exemple.test/r")
    assert folder and (folder / "model.txt").exists() and (folder / "lookups").is_dir()


def test_same_model_is_not_downloaded_again(artifacts, release):
    release["metrics.json"] = (artifacts / "metrics.json").read_bytes()
    assert latest.newer_artifacts(artifacts, "https://exemple.test/r") is None


def test_unreachable_or_broken_release_keeps_the_local_model(artifacts, release):
    release[latest.ARCHIVE] = b"pas une archive"
    assert latest.newer_artifacts(artifacts, "https://exemple.test/r") is None
    release.clear()
    assert latest.newer_artifacts(artifacts, "https://exemple.test/r") is None


@pytest.mark.parametrize("broken", [False, True])
def test_api_uses_the_published_model_or_falls_back(artifacts, release, monkeypatch, broken):
    from api.main import predictor

    monkeypatch.setenv("ARTIFACTS_DIR", str(artifacts))
    monkeypatch.setenv("MODEL_RELEASE_URL", "https://exemple.test/r")
    if broken:  # archive lisible, mais modèle incomplet
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            tar.add(artifacts / "metrics.json", arcname="metrics.json")
        release[latest.ARCHIVE] = buf.getvalue()
    predictor.cache_clear()
    try:
        assert predictor().metrics["trained_at"].startswith("2099") is not broken
    finally:
        predictor.cache_clear()
