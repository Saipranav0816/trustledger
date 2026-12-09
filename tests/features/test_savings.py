"""Savings add-on (money saved) and General Fund donor alerts, with add-ons on."""
from tests.conftest import purchase


def test_saved_shown_on_need_after_cheaper_bill(as_role, funded_case):
    c = as_role("admin")
    purchase(c, funded_case["code"], 1200)
    r = c.get(f"/case/{funded_case['code']}")
    assert "Money saved by smart buying" in r.text and "₹300" in r.text


def test_nothing_shown_before_purchase(as_role, funded_case):
    c = as_role("admin")
    assert "Money saved by smart buying" not in c.get(f"/case/{funded_case['code']}").text


def test_home_total(as_role, funded_case):
    c = as_role("admin")
    purchase(c, funded_case["code"], 1000)
    assert "Saved by smart buying" in c.get("/").text


def test_donor_alert_names_general_fund(as_role, approved_case):
    c = as_role("donor")
    from tests.core.test_fund import give_general
    give_general(c, 500)
    c = as_role("admin")
    c.post("/admin/fund/allocate", data={"case_code": approved_case["code"], "amount": "500"}, follow_redirects=False)
    n = __import__('app.db', fromlist=['get_db']).get_db().notifications.find_one({"case_code": approved_case["code"]})
    assert n and "General Fund gift" in n["message"]
