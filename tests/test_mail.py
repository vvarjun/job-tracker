from datetime import datetime
from types import SimpleNamespace

from app.main import app
from app.models import Status
from app.routers.mail import get_client
from app.services.email_parser import classify, match_company, should_update
from app.services.mail_client import MailFetchError, MailMessage


# ---------- pure functions: no database, no network ----------

def test_classify():
    assert classify("Interview invitation - Backend Engineer", "") == Status.INTERVIEW
    assert classify("Your application", "Unfortunately we will not be moving forward.") == Status.REJECTED
    assert classify("Next steps", "Please complete the HackerRank assessment") == Status.ASSESSMENT
    assert classify("Thank you for applying", "") == Status.APPLIED
    assert classify("Your Swiggy order", "Your food is on the way") is None


def test_rejection_wins_over_interview_words():
    body = "Thank you for taking the time to interview with us. Unfortunately, we have decided..."
    assert classify("Update", body) == Status.REJECTED


def test_should_update_only_moves_forward():
    assert should_update(Status.APPLIED, Status.INTERVIEW)
    assert should_update(Status.INTERVIEW, Status.REJECTED)
    assert not should_update(Status.INTERVIEW, Status.APPLIED)  # old email, don't go back
    assert not should_update(Status.REJECTED, Status.INTERVIEW)  # final stays final
    assert not should_update(Status.APPLIED, None)


def test_match_company_prefers_longest_name():
    apps = [SimpleNamespace(company="Depot"), SimpleNamespace(company="Material Depot")]
    match = match_company("careers@materialdepot.in", "Hello", "", apps)
    assert match.company == "Material Depot"
    assert match_company("noreply@swiggy.in", "Order", "", apps) is None


# ---------- the /mail/sync endpoint with a fake mail client ----------

class FakeMailClient:
    def __init__(self, messages):
        self.messages = messages

    def fetch_recent(self, days):
        return self.messages


def _msg(mid, sender, subject, body="", day=1):
    return MailMessage(mid, sender, subject, body, datetime(2026, 12, day, 10, 0))


def _use(messages):
    app.dependency_overrides[get_client] = lambda: FakeMailClient(messages)


def test_sync_updates_status_and_is_idempotent(client):
    app_id = client.post("/applications", json={"company": "Cekura", "role": "MTS"}).json()["id"]
    client.post("/applications", json={"company": "Razorpay", "role": "SDE"})

    _use([
        _msg("<1>", "Cekura Hiring <jobs@cekura.ai>", "Interview invitation", day=2),
        _msg("<2>", "Swiggy <no-reply@swiggy.in>", "Your order is on the way", day=3),
        _msg("<3>", "Razorpay <careers@razorpay.com>", "Thank you for applying", day=1),
    ])

    result = client.post("/mail/sync").json()
    assert result["emails_checked"] == 3
    assert result["matched"] == 2           # the Swiggy email is ignored
    assert result["status_updates"] == 1    # Razorpay was already "applied"
    assert client.get(f"/applications/{app_id}").json()["status"] == "interview"

    again = client.post("/mail/sync").json()
    assert again["matched"] == 0            # nothing is processed twice


def test_later_rejection_overrides_interview(client):
    app_id = client.post("/applications", json={"company": "Cekura", "role": "MTS"}).json()["id"]
    _use([
        _msg("<b>", "jobs@cekura.ai", "Update", "Unfortunately we are not moving forward", day=5),
        _msg("<a>", "jobs@cekura.ai", "Interview invitation", day=2),
    ])
    client.post("/mail/sync")
    assert client.get(f"/applications/{app_id}").json()["status"] == "rejected"
    events = client.get("/mail/events", params={"application_id": app_id}).json()
    assert len(events) == 2


def test_mail_server_error_returns_502(client):
    class Broken:
        def fetch_recent(self, days):
            raise MailFetchError("login failed")

    app.dependency_overrides[get_client] = lambda: Broken()
    res = client.post("/mail/sync")
    assert res.status_code == 502
    assert "login failed" in res.json()["detail"]


def test_missing_mail_config_returns_503(client, monkeypatch):
    for var in ("IMAP_HOST", "IMAP_USER", "IMAP_PASSWORD"):
        monkeypatch.delenv(var, raising=False)
    assert client.post("/mail/sync").status_code == 503
