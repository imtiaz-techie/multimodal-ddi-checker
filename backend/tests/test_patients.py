"""PHR: patients, family profiles, allergies, conditions, medications, reports, access control."""

import io


def _pid(user):
    return user["patient_id"]


def test_family_profile_crud(client, user):
    h = user["headers"]
    r = client.post("/api/patients", headers=h, json={"full_name": "Child One", "relationship_to_owner": "child",
                                                      "date_of_birth": "2015-05-01", "sex": "female"})
    assert r.status_code == 201
    child = r.json()["id"]
    assert client.patch(f"/api/patients/{child}", headers=h, json={"notes": "asthma since 2020"}).json()["notes"]
    assert len(client.get("/api/patients", headers=h).json()) == 2
    assert client.delete(f"/api/patients/{child}", headers=h).status_code == 204
    assert client.get(f"/api/patients/{child}", headers=h).status_code == 404


def test_cannot_delete_own_profile(client, user):
    assert client.delete(f"/api/patients/{_pid(user)}", headers=user["headers"]).status_code == 400


def test_future_birth_date_rejected(client, user):
    r = client.post("/api/patients", headers=user["headers"], json={"full_name": "X", "date_of_birth": "2999-01-01"})
    assert r.status_code == 422


def test_users_cannot_access_each_others_records(client, user, other_user):
    pid = _pid(user)
    client.post(f"/api/patients/{pid}/allergies", headers=user["headers"], json={"substance": "penicillin"})
    oh = other_user["headers"]
    assert client.get(f"/api/patients/{pid}", headers=oh).status_code == 404
    assert client.get(f"/api/patients/{pid}/allergies", headers=oh).status_code == 404
    assert client.get(f"/api/patients/{pid}/medications", headers=oh).status_code == 404
    assert client.post(f"/api/patients/{pid}/allergies", headers=oh, json={"substance": "x-y"}).status_code == 404
    assert client.post(f"/api/patients/{pid}/safety-checks", headers=oh, json={}).status_code == 404
    # and the other user's own list does not include it
    assert pid not in [p["id"] for p in client.get("/api/patients", headers=oh).json()]


def test_allergy_and_condition_crud(client, user):
    h, pid = user["headers"], _pid(user)
    a = client.post(f"/api/patients/{pid}/allergies", headers=h,
                    json={"substance": "Penicillin", "reaction": "rash", "severity": "moderate"}).json()
    assert [x["substance"] for x in client.get(f"/api/patients/{pid}/allergies", headers=h).json()] == ["Penicillin"]
    assert client.delete(f"/api/patients/{pid}/allergies/{a['id']}", headers=h).status_code == 204
    c = client.post(f"/api/patients/{pid}/conditions", headers=h,
                    json={"name": "Chronic kidney disease", "diagnosed_on": "2020-01-10"}).json()
    r = client.patch(f"/api/patients/{pid}/conditions/{c['id']}", headers=h, json={"status": "resolved"})
    assert r.json()["status"] == "resolved"
    assert client.delete(f"/api/patients/{pid}/conditions/{c['id']}", headers=h).status_code == 204


def test_medication_add_resolves_product(client, user):
    h, pid = user["headers"], _pid(user)
    r = client.post(f"/api/patients/{pid}/medications", headers=h,
                    json={"name": "Seclo", "strength": "20mg", "frequency": "0+1+0"})
    assert r.status_code == 201, r.text
    med = r.json()["medication"]
    assert med["generic"] == "Omeprazole" and med["dosage_form"] == "Capsule (Delayed Release)"
    stopped = client.patch(f"/api/patients/{pid}/medications/{med['id']}", headers=h, json={"status": "stopped"})
    assert stopped.json()["status"] == "stopped" and stopped.json()["end_date"]
    active = client.get(f"/api/patients/{pid}/medications?status_filter=active", headers=h).json()
    assert med["id"] not in [m["id"] for m in active]


def test_misspelled_medication_needs_confirmation(client, user):
    h, pid = user["headers"], _pid(user)
    r = client.post(f"/api/patients/{pid}/medications", headers=h, json={"name": "Sec1o", "strength": "20mg"})
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert any(c["name"] == "seclo" for c in detail["candidates"])
    r = client.post(f"/api/patients/{pid}/medications?confirm_uncertain=true", headers=h,
                    json={"name": "Sec1o", "strength": "20mg"})
    assert r.status_code == 201
    assert r.json()["medication"]["match_status"] == "unverified"


def test_duplicate_medication_entries_kept(client, user):
    h, pid = user["headers"], _pid(user)
    for _ in range(2):
        assert client.post(f"/api/patients/{pid}/medications", headers=h, json={"name": "Napa"}).status_code == 201
    assert len(client.get(f"/api/patients/{pid}/medications", headers=h).json()) == 2


def test_medical_report_upload_download_delete(client, user):
    h, pid = user["headers"], _pid(user)
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    r = client.post(f"/api/patients/{pid}/reports", headers=h, data={"title": "CBC report"},
                    files={"file": ("../../evil name.png", io.BytesIO(png), "image/png")})
    assert r.status_code == 201, r.text
    rep = r.json()
    assert rep["original_filename"] == "evil name.png"   # path parts stripped
    got = client.get(f"/api/patients/{pid}/reports/{rep['id']}/file", headers=h)
    assert got.status_code == 200 and got.content == png
    assert client.delete(f"/api/patients/{pid}/reports/{rep['id']}", headers=h).status_code == 204
