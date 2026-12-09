"""WhatsApp share buttons: wa.me links with public info only (no beneficiary phone)."""
from urllib.parse import unquote

import pytest

from app.db import get_db


@pytest.mark.features("whatsapp")
def test_share_links(client, funded_case):
    page = client.get(f"/case/{funded_case['code']}").text
    assert "https://wa.me/?text=" in page
    don = get_db().donations.find_one({"case_code": funded_case["code"], "status": "paid"})
    rec = unquote(client.get(f"/receipt/{don['contribution_id']}").text)
    assert "Follow my rupee" in rec and f"/trail/{don['contribution_id']}" in rec
    assert funded_case["beneficiary"]["phone"] not in unquote(page)
