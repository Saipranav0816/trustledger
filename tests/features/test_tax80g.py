"""80G receipts and the yearly donation statement (10BD layout)."""
import csv
import io

import pytest

from app.db import get_db
from app.features.tax80g import fy_of, words


def test_words_and_fy():
    assert words(123456) == "One Lakh Twenty Three Thousand Four Hundred Fifty Six"
    assert fy_of("2026-12-09T05:00:00+00:00") == "2026-27"
    assert fy_of("2027-03-31T20:00:00+00:00") == "2027-28"  # 1:30 AM IST on 1 April


@pytest.mark.features("tax80g")
def test_receipt_needs_pan_then_shows(client, as_role, funded_case):
    don = get_db().donations.find_one({"case_code": funded_case["code"], "status": "paid"})
    c = as_role("donor")
    r = c.get(f"/tax/receipt/{don['contribution_id']}", follow_redirects=False)
    assert "/tax/profile" in r.headers["location"]
    assert "PAN must" in c.get(c.post("/tax/profile", data={"pan": "BAD", "address": "x"}, follow_redirects=False).headers["location"]).text
    c.post("/tax/profile", data={"pan": "abcde1234f", "address": "12 MG Road, Bengaluru 560001"})
    page = c.get(f"/tax/receipt/{don['contribution_id']}").text
    assert "ABCDE1234F" in page and "Fifteen Hundred" not in page and "One Thousand Five Hundred" in page
    assert "ABCDE1234F" not in c.get(f"/receipt/{don['contribution_id']}").text  # public receipt never shows PAN
    c.cookies.clear()
    assert c.get(f"/tax/receipt/{don['contribution_id']}", follow_redirects=False).status_code in (303, 401, 403)


@pytest.mark.features("tax80g")
def test_statement_csv(client, as_role, funded_case):
    don = get_db().donations.find_one({"case_code": funded_case["code"], "status": "paid"})
    get_db().tax_profiles.insert_one({"user_id": don["donor_id"], "pan": "ABCDE1234F", "address": "Bengaluru 560001", "id_code": "PAN"})
    c = as_role("admin")
    fy = fy_of(don["paid_at"])
    rows = list(csv.reader(io.StringIO(c.get(f"/admin/tax/10bd.csv?fy={fy}").content.decode("utf-8-sig"))))
    assert rows[0][0] == "Sr. No." and len(rows[0]) == 12
    assert rows[1][3] == "ABCDE1234F" and rows[1][-1] == "1500"
    assert get_db().ledger.find_one({"event": "tax.statement_exported"})
