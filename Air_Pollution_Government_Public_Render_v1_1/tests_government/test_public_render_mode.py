"""Public Render edition: the bundled archive runs without a MySQL server."""
import pytest
from fastapi.testclient import TestClient
from web_api import app

client = TestClient(app)


def test_health_reports_read_only_archive(monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    response = client.get("/api/health")
    assert response.status_code == 200
    archive = response.json()["mysql"]
    assert archive["connected"] is True
    assert archive["mode"] == "public-read-only"
    assert archive["counts"]["stations"] == 570
    assert archive["counts"]["readings"] == 3990
    assert archive["counts"]["snapshots"] == 1


@pytest.mark.parametrize("url", [
    "/api/summary", "/api/stations", "/api/stations/options",
    "/api/locations/suggest?q=hyd", "/api/stations/1/readings",
    "/api/stations/compare?station_ids=1,2&pollutant=PM2.5",
    "/api/export/summary.csv", "/api/export/readings.csv?station_id=1",
])
def test_archive_endpoints_without_mysql(monkeypatch, url):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    response = client.get(url)
    assert response.status_code == 200, response.text


def test_hyderabad_station_choices(monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    places = client.get("/api/locations/suggest?q=hyderabad").json()["places"]
    stations = [place for place in places if place["type"] == "archived_station"]
    assert len(stations) >= 10
    assert all(place["station_id"] for place in stations)


@pytest.mark.parametrize("method,path,payload", [
    ("post", "/api/notes", {"station_id": 1, "category": "Observation", "note": "Test"}),
    ("put", "/api/notes/1", {"category": "Observation", "note": "Test"}),
    ("delete", "/api/notes/1", None),
])
def test_public_note_writes_refused(monkeypatch, method, path, payload):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    result = getattr(client, method)(path, json=payload) if payload else getattr(client, method)(path)
    assert result.status_code == 403


def test_public_note_reads_are_empty(monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    result = client.get("/api/notes")
    assert result.status_code == 200
    assert result.json()["read_only"] is True
    assert result.json()["notes"] == []


def test_invalid_coordinates_still_rejected(monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "1")
    assert client.get("/api/predict?lat=0&lon=0").status_code == 422
    assert client.get("/api/live?lat=0&lon=0").status_code == 422


def test_public_frontend_has_read_only_research_view():
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "web/app.js").read_text(encoding="utf8")
    assert "const PUBLIC_DEMO = true;" in js
    assert "async function renderResearchPublic" in js
    assert "return renderResearchPublic(ctx);" in js
