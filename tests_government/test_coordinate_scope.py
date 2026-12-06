"""Regression tests: 0,0 cannot fetch Government environmental data or predictions."""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from web_api import app

client = TestClient(app)


@pytest.mark.parametrize("path", ["/api/live", "/api/weather", "/api/predict"])
@pytest.mark.parametrize("coords", ["lat=0&lon=0", "lat=51.5&lon=-0.1", "lat=-13&lon=78"])
def test_non_indian_coordinates_are_refused(path, coords):
    with patch("web_data.live_air") as air, patch("web_data.live_weather") as weather, patch("web_data.predict_location") as predict:
        response = client.get(f"{path}?{coords}")
        assert response.status_code == 422
        assert "supported Indian geographic window" in response.json()["detail"]
        air.assert_not_called()
        weather.assert_not_called()
        predict.assert_not_called()


@pytest.mark.parametrize("path,target", [
    ("/api/live", "live_air"),
    ("/api/weather", "live_weather"),
    ("/api/predict", "predict_location"),
])
def test_valid_india_coordinates_reach_service(path, target):
    with patch(f"web_data.{target}", return_value={"ok": True}) as run:
        response = client.get(f"{path}?lat=17.385&lon=78.4867")
        assert response.status_code == 200, response.text
        assert response.json() == {"ok": True}
        run.assert_called_once_with(17.385, 78.4867)


def test_saved_browser_location_and_manual_inputs_apply_same_window():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "web" / "app.js").read_text(encoding="utf8")
    assert "location: restoreIndiaLocation()" in src
    assert "insideIndiaBounds(lat, lon)" in src
    assert "insideIndiaBounds(latitude, longitude)" in src
    assert "INDIA_COORD_ERROR" in src
