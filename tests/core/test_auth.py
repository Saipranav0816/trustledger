from tests.conftest import login


def test_home_and_health(client):
    assert client.get("/").status_code == 200
    assert client.get("/health").json() == {"ok": True}


def test_demo_users_can_log_in(client):
    for email, home in [("admin@demo.org", "/admin"), ("coord@demo.org", "/coordinator"),
                        ("donor@demo.org", "/needs")]:
        client.cookies.clear()
        r = login(client, email)
        assert r.headers["location"] == home


def test_wrong_password(client):
    r = client.post("/login", data={"email": "admin@demo.org", "password": "nope"})
    assert r.status_code == 401


def test_donor_gets_403_on_admin(as_role):
    c = as_role("donor")
    assert c.get("/admin").status_code == 403
    assert c.get("/coordinator").status_code == 403


def test_anonymous_redirected_to_login(client):
    r = client.get("/admin", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_register_makes_donor_only(client):
    r = client.post("/register", data={"name": "New Donor", "email": "n@x.org", "password": "secret1"},
                    follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/needs"
    assert client.get("/admin").status_code == 403


def test_masking():
    from app.core.privacy import mask_name, mask_phone
    assert mask_name("Ramesh Kumar") == "R*** K***"
    assert mask_phone("9876543221") == "98******21"


def test_login_returns_to_next_page(client):
    r = client.post("/login", data={"email": "admin@demo.org", "password": "demo1234", "next": "/ledger"},
                    follow_redirects=False)
    assert r.headers["location"] == "/ledger"
    client.cookies.clear()
    r = client.post("/login", data={"email": "admin@demo.org", "password": "demo1234", "next": "//evil.com"},
                    follow_redirects=False)
    assert r.headers["location"] == "/admin"
