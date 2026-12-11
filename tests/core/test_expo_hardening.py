import pytest
from app.core.files import FileError,validate_contents
from app.features.redflags.listeners import photo_predates_case
from tests.conftest import make_png

def test_exif_same_second():
    assert not photo_predates_case("2026-12-11T20:00:00","2026-12-11T14:30:00.567890+00:00")
    assert photo_predates_case("2026-12-11T19:59:59","2026-12-11T14:30:00.567890+00:00")

def test_upload_content():
    validate_contents(make_png("valid"),".png")
    for data,ext in [(b"MZ",".jpg"),(make_png("valid"),".jpg"),(b"not PDF",".pdf")]:
        with pytest.raises(FileError): validate_contents(data,ext)

def test_public_ledger_minimizes_fields(client,approved_case):
    client.cookies.clear()
    rows=client.get("/api/ledger").json()
    assert rows and all("ref_id" not in r and not r["extra"] and "@" not in r["actor"] for r in rows)
    assert all("created_by" not in r["facts"] for r in rows)
    assert client.get("/ledger?verify=1").status_code==200
