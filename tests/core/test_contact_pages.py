"""Public information and private contact route regression tests."""
from app.db import get_db


def test_public_information_pages(client):
    for url, needle in (
        ("/about", "accountable giving"),
        ("/how-it-works", "Your contribution"),
        ("/faq", "Answers to what people ask most"),
        ("/contact", "Send message"),
    ):
        response = client.get(url)
        assert response.status_code == 200, (url, response.text[:300])
        assert needle in response.text


def test_contact_is_validated_saved_privately_and_admin_only(client, as_role):
    bad = client.post("/contact", data={
        "name": "A", "email": "invalid", "subject": "General question", "message": "Hi there"
    }, follow_redirects=False)
    assert bad.status_code == 422
    assert get_db().support_messages.count_documents({}) == 0
    message = "Please clarify how I can inspect a receipt."
    saved = client.post("/contact", data={
        "name": "Guest", "email": "guest@example.org", "subject": "Donation support", "message": message
    }, follow_redirects=False)
    assert saved.status_code == 303
    assert "/contact?sent=1" in saved.headers["location"]
    assert get_db().support_messages.count_documents({}) == 1
    anonymous = client.get("/admin/support", follow_redirects=False)
    assert anonymous.status_code == 303
    assert as_role("donor").get("/admin/support").status_code == 403
    admin = as_role("admin").get("/admin/support")
    assert admin.status_code == 200
    assert message in admin.text


def test_honeypot_does_not_store_spam(client):
    response = client.post("/contact", data={
        "name": "Spam", "email": "a@example.com", "subject": "General question",
        "message": "A long automated message.", "website": "https://spam.example"
    }, follow_redirects=False)
    assert response.status_code == 303
    assert get_db().support_messages.count_documents({}) == 0
