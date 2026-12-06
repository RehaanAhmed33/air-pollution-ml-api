"""Public website must work with no MySQL, even if Render inherited older env."""
from fastapi.testclient import TestClient

from web_api import app
import web_data

client = TestClient(app)


def test_archive_not_mysql_even_if_old_environment_value(monkeypatch):
    monkeypatch.setenv("PUBLIC_DEMO", "0")
    monkeypatch.setenv("MYSQL_HOST", "invalid-host.example")
    assert web_data.public_demo_enabled()
    result = client.get("/api/health")
    assert result.status_code == 200
    data = result.json()
    assert data["mode"] == "public-read-only"
    assert data["version"] == "5.3.2-government-public-archive"
    assert data["archive"]["connected"]
    assert data["archive"]["mode"] == "public-read-only"
    assert data["archive"]["counts"]["stations"] == 570
    assert data["archive"]["counts"]["readings"] == 3990
    assert data["mysql"] == data["archive"]
    assert len(client.get("/api/stations").json()["stations"]) == 570


def test_index_not_cacheable_and_has_new_asset_urls():
    response = client.get("/")
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    assert response.text.count("20261206-public-archive-1-1") == 3
    js = client.get("/web/app.js")
    assert js.status_code == 200
    assert "Backend online · Archive ready" in js.text
    assert "const PUBLIC_DEMO = true;" in js.text


def test_private_investigation_writes_remain_disabled():
    result = client.post("/api/notes", json={
        "station_id": 1, "category": "Observation", "note": "Untrusted public note"
    })
    assert result.status_code == 403
