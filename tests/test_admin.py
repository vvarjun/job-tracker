"""The Django admin mounted at /admin: login, list pages, and data shared with the API."""
import re

import pytest
from django.contrib.auth import get_user_model

TEST_USER, TEST_PASS = "admin-test", "test-only-pass-123"


@pytest.fixture
def admin_client(client):
    User = get_user_model()
    if not User.objects.filter(username=TEST_USER).exists():
        User.objects.create_superuser(TEST_USER, "admin@example.com", TEST_PASS)

    page = client.get("/admin/login/")
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.text).group(1)
    res = client.post(
        "/admin/login/?next=/admin/",
        data={"username": TEST_USER, "password": TEST_PASS, "csrfmiddlewaretoken": token},
        follow_redirects=False,
    )
    assert res.status_code == 302, "login failed"
    return client


def test_admin_requires_login(client):
    res = client.get("/admin/", follow_redirects=False)
    assert res.status_code == 302
    assert "/admin/login/" in res.headers["location"]


def test_admin_css_is_served(client):
    assert client.get("/admin-static/admin/css/base.css").status_code == 200


def test_application_created_by_api_shows_in_admin(admin_client):
    admin_client.post("/applications", json={"company": "Cekura", "role": "MTS", "status": "interview"})

    page = admin_client.get("/admin/tracker/application/")
    assert page.status_code == 200
    assert "Cekura" in page.text
    assert "Interview" in page.text  # the coloured status badge


def test_change_in_admin_is_visible_to_api(admin_client):
    app_id = admin_client.post("/applications", json={"company": "Razorpay", "role": "SDE"}).json()["id"]

    page = admin_client.get("/admin/tracker/application/")
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.text).group(1)
    res = admin_client.post(
        "/admin/tracker/application/",
        data={"action": "mark_offer", "_selected_action": [str(app_id)], "csrfmiddlewaretoken": token},
        follow_redirects=False,
    )
    assert res.status_code == 302

    assert admin_client.get(f"/applications/{app_id}").json()["status"] == "offer"


def test_all_admin_pages_load(admin_client):
    for path in ("/admin/", "/admin/tracker/resume/", "/admin/tracker/emailevent/"):
        assert admin_client.get(path).status_code == 200, path


def test_resumes_cannot_be_added_in_admin(admin_client):
    assert admin_client.get("/admin/tracker/resume/add/").status_code == 403
