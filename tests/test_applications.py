def _create(client, **overrides):
    payload = {"company": "Cekura", "role": "Backend Engineer", **overrides}
    res = client.post("/applications", json=payload)
    assert res.status_code == 201, res.text
    return res.json()


def test_create_and_get(client):
    created = _create(client, location="Bangalore")
    assert created["status"] == "applied"
    assert created["applied_on"]  # filled in by the database default

    res = client.get(f"/applications/{created['id']}")
    assert res.status_code == 200
    assert res.json()["location"] == "Bangalore"


def test_validation_rejects_empty_company(client):
    res = client.post("/applications", json={"company": "", "role": "Dev"})
    assert res.status_code == 422


def test_get_missing_returns_404(client):
    assert client.get("/applications/999").status_code == 404


def test_filter_by_status_and_company(client):
    _create(client, company="Cekura")
    _create(client, company="Material Depot", status="interview")
    _create(client, company="Razorpay", status="interview")

    interviews = client.get("/applications", params={"status": "interview"}).json()
    assert {a["company"] for a in interviews} == {"Material Depot", "Razorpay"}

    search = client.get("/applications", params={"company": "material"}).json()
    assert [a["company"] for a in search] == ["Material Depot"]


def test_patch_only_changes_sent_fields(client):
    created = _create(client, notes="referred by a friend")
    res = client.patch(f"/applications/{created['id']}", json={"status": "interview"})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "interview"
    assert body["notes"] == "referred by a friend"  # untouched


def test_unknown_resume_id_is_rejected(client):
    res = client.post("/applications", json={"company": "X Corp", "role": "Dev", "resume_id": 42})
    assert res.status_code == 400


def test_delete(client):
    created = _create(client)
    assert client.delete(f"/applications/{created['id']}").status_code == 204
    assert client.get(f"/applications/{created['id']}").status_code == 404


def test_stats(client):
    _create(client, status="applied")
    _create(client, status="interview")
    _create(client, status="rejected")
    _create(client, status="withdrawn")

    stats = client.get("/applications/stats").json()
    assert stats["total"] == 4
    assert stats["by_status"]["interview"] == 1
    # 2 of the 3 non-withdrawn applications got a reply
    assert stats["response_rate"] == round(2 / 3, 3)
