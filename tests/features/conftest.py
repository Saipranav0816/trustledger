import os

import pytest
from fastapi.testclient import TestClient

ALL = "redflags,qr,dashboard,notify,myimpact,concerns,trust,signatures,thanks,voice,catalog,fairprice,aiprice,livewall,tracker,whatsapp,tax80g,savings"  # twofa tested on its own


@pytest.fixture()
def client(request, monkeypatch):
    """Same as the core client, but with add-ons switched on (mark: @pytest.mark.features("a,b"))."""
    marker = request.node.get_closest_marker("features")
    monkeypatch.setenv("FEATURES", marker.args[0] if marker else ALL)
    from app import db
    from app.config import get_settings
    get_settings.cache_clear()
    db.reset_db()
    from app.main import create_app
    with TestClient(create_app()) as c:
        yield c
    get_settings.cache_clear()
