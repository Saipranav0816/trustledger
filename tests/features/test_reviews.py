"""Donor reviews add-on: only donors who have given can post, admins can hide, home shows them."""
import pytest

from app.db import get_db
from tests.conftest import loc

pytestmark = pytest.mark.features("reviews")

GOOD = {"rating": "5", "text": "I could see the bill and the delivery photo. Very clear.", "place": "Bengaluru"}


def test_public_page_lists_nothing_yet(client):
    r = client.get("/reviews")
    assert r.status_code == 200 and "Be the first" in r.text
    assert "tl-reviews" not in client.get("/").text  # home section hidden until a review exists


def test_donor_without_gift_cannot_post(as_role):
    c = as_role("donor")
    r = c.post("/reviews", data=GOOD, follow_redirects=False)
    assert "after their first gift" in loc(r)
    assert get_db().reviews.count_documents({}) == 0


def test_anonymous_redirected_to_login(client):
    r = client.post("/reviews", data=GOOD, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_donor_with_gift_posts_once_and_updates(as_role, funded_case):
    c = as_role("donor")
    assert "Share your experience" in c.get("/reviews").text
    r = c.post("/reviews", data=GOOD, follow_redirects=False)
    assert "review is live" in loc(r)
    c.post("/reviews", data={**GOOD, "rating": "4", "text": "Updated: still very happy with the receipts."}, follow_redirects=False)
    rows = list(get_db().reviews.find())
    assert len(rows) == 1 and rows[0]["rating"] == 4 and rows[0]["name"].endswith(".")
    page = c.get("/").text
    assert "Updated: still very happy" in page and "tl-reviews" in page


@pytest.mark.parametrize("data,msg", [({"rating": "9"}, "1 to 5"), ({"text": "too short"}, "15 and 600")])
def test_validation(as_role, funded_case, data, msg):
    c = as_role("donor")
    r = c.post("/reviews", data={**GOOD, **data}, follow_redirects=False)
    assert msg in loc(r)
    assert get_db().reviews.count_documents({}) == 0


def test_admin_can_hide_and_show(as_role, funded_case):
    c = as_role("donor")
    c.post("/reviews", data=GOOD, follow_redirects=False)
    rid = str(get_db().reviews.find_one()["_id"])
    assert c.post(f"/admin/reviews/{rid}/hide", follow_redirects=False).status_code in (302, 303, 401, 403)
    assert get_db().reviews.find_one()["hidden"] is False
    a = as_role("admin")
    assert "Review hidden" in loc(a.post(f"/admin/reviews/{rid}/hide", follow_redirects=False))
    assert "I could see the bill" not in a.get("/").text
    assert "Show" in a.get("/reviews").text  # admins still see hidden ones, with a Show button
    a.cookies.clear()
    assert "I could see the bill" not in a.get("/reviews").text
    a = as_role("admin")
    assert "shown again" in loc(a.post(f"/admin/reviews/{rid}/show", follow_redirects=False))
    assert "not found" in loc(a.post("/admin/reviews/zzz/hide", follow_redirects=False))
