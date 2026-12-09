"""Savings add-on: shows money saved when bills come in under plan. Written 9 Dec, NOT run yet."""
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
