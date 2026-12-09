"""طالب 1 — الدخول والصلاحيات: login / logout / login_required / home_redirect."""
import pytest


def test_login_with_valid_student_id_redirects_to_student_dashboard(client):
    r = client.post("/login", data={"identify": "S1001"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/home")
    r = client.get("/home")
    assert r.headers["Location"].endswith("/student")


def test_login_is_case_insensitive_and_trims_spaces(client):
    client.post("/login", data={"identify": "  d01 "})
    assert client.get("/home").headers["Location"].endswith("/doctor")


def test_login_with_unknown_id_shows_error_and_no_session(client):
    r = client.post("/login", data={"identify": "X999"})
    assert r.status_code == 200
    assert "not registered".encode() in r.data
    assert client.get("/student").status_code == 302  # لسه مش مسجّل


def test_logout_clears_session(login):
    c = login("S1001")
    assert c.get("/student").status_code == 200
    c.get("/logout")
    assert c.get("/student").headers["Location"].endswith("/login")


@pytest.mark.parametrize("path", ["/student", "/doctor", "/discussion", "/notifications", "/api/live"])
def test_protected_pages_redirect_anonymous_to_login(client, path):
    r = client.get(path)
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")


def test_student_cannot_open_doctor_area_and_vice_versa(login):
    assert login("S1001").get("/doctor").headers["Location"].endswith("/home")
    assert login("D01").get("/student").headers["Location"].endswith("/home")


def test_login_page_redirects_if_already_logged_in(login):
    assert login("S1001").get("/login").headers["Location"].endswith("/home")


def test_landing_and_contact_form(client):
    assert client.get("/").status_code == 200
    r = client.post("/api/send", json={"name": "x", "msg": "hi"})
    assert r.get_json() == {"ok": True}
