PDF = b"%PDF-1.4 fake resume content"


def _upload(client, label="Backend - Dec", name="resume.pdf", content=PDF):
    return client.post(
        "/resumes",
        data={"label": label},
        files={"file": (name, content, "application/pdf")},
    )


def test_upload_list_and_download(client):
    res = _upload(client)
    assert res.status_code == 201, res.text
    resume = res.json()
    assert resume["original_filename"] == "resume.pdf"
    assert resume["size_bytes"] == len(PDF)

    listed = client.get("/resumes").json()
    assert len(listed) == 1 and listed[0]["times_used"] == 0

    download = client.get(f"/resumes/{resume['id']}/download")
    assert download.status_code == 200
    assert download.content == PDF


def test_rejects_wrong_file_type(client):
    res = _upload(client, name="resume.exe")
    assert res.status_code == 415


def test_rejects_too_large_file(client):
    res = _upload(client, content=b"x" * (5 * 1024 * 1024 + 1))
    assert res.status_code == 413


def test_filename_cannot_escape_upload_folder(client):
    res = _upload(client, name="../../evil.pdf")
    assert res.status_code == 201
    assert res.json()["original_filename"] == "evil.pdf"


def test_times_used_counts_applications(client):
    resume_id = _upload(client).json()["id"]
    for company in ("Cekura", "Razorpay"):
        client.post("/applications", json={"company": company, "role": "Dev", "resume_id": resume_id})

    assert client.get("/resumes").json()[0]["times_used"] == 2


def test_deleting_resume_keeps_applications(client):
    resume_id = _upload(client).json()["id"]
    app_id = client.post(
        "/applications", json={"company": "Cekura", "role": "Dev", "resume_id": resume_id}
    ).json()["id"]

    assert client.delete(f"/resumes/{resume_id}").status_code == 204
    application = client.get(f"/applications/{app_id}").json()
    assert application["resume_id"] is None
