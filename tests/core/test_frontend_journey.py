"""Focused public design regression: real routes, no mocked verification outcomes."""
from fastapi.testclient import TestClient
from app.main import create_app


def test_public_illustrative_journey_and_navigation():
    with TestClient(create_app()) as client:
        response = client.get("/")
        assert response.status_code == 200
        html = response.text
        assert 'id="follow-my-rupee"' in html
        assert "Illustrative journey" in html
        assert 'data-rj-path' in html
        assert 'data-rj-coin' in html
        assert 'data-rj-next' in html
        assert 'data-rj-replay' in html
        assert 'rupee-journey.js' in html
        assert 'design-2026.css' in html
        assert 'href="/ledger?verify=1"' in html
        assert 'href="/needs"' in html


def test_public_journey_assets_are_served():
    with TestClient(create_app()) as client:
        for path in ("/static/rupee-journey.js", "/static/rupee-journey.css", "/static/design-2026.css"):
            response = client.get(path)
            assert response.status_code == 200, path
