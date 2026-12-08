"""End-to-end workflow and safety-check API tests (proposal workflow steps 1-14)."""


def _setup_patient(client, user):
    h, pid = user["headers"], user["patient_id"]
    client.post(f"/api/patients/{pid}/allergies", headers=h, json={"substance": "penicillin"})
    client.post(f"/api/patients/{pid}/conditions", headers=h, json={"name": "chronic kidney disease"})
    r = client.post(f"/api/patients/{pid}/medications", headers=h, json={"name": "Warfarin", "frequency": "0+0+1"})
    assert r.status_code == 201, r.text
    return h, pid


def test_full_workflow_end_to_end(client, user, rag_index):
    h, pid = _setup_patient(client, user)
    # upload (text) -> extraction -> review -> confirm
    rx = client.post(f"/api/patients/{pid}/prescriptions/text", headers=h, json={
        "text": "Tab. Ibuprofen 400mg 1+0+1 x 5 days\nCap. Moxacil 500mg 1+1+1\nCap. Seclo 20mg 0+1+0"}).json()
    base = f"/api/patients/{pid}/prescriptions/{rx['id']}"
    client.put(f"{base}/review", headers=h, json={"items": [{"id": i["id"], "confirmed": True} for i in rx["items"]]})
    assert client.post(f"{base}/confirm", headers=h).status_code == 200

    # safety analysis with RAG evidence
    r = client.post(f"/api/patients/{pid}/safety-checks", headers=h, json={"explain": True})
    assert r.status_code == 201, r.text
    res = r.json()
    inputs = [m["input"] for m in res["consolidated_medications"]]
    assert "Warfarin" in inputs and len(inputs) == 4      # active meds incl. the 3 confirmed items
    assert any(a["pair"] == "warfarin + ibuprofen" and a["severity"] == "Major" for a in res["ddi_alerts"])
    assert any(a["ingredient"] == "amoxicillin" for a in res["allergy_alerts"])
    assert any(c["generic"] == "ibuprofen" for c in res["condition_warnings"])
    assert res["is_confirmed_safe"] is False and res["disclaimer"]
    assert res["evidence"], "RAG evidence section expected"
    assert all(e["status"] in ("grounded", "insufficient_evidence") for e in res["evidence"])
    assert "Seclo 20mg" in " ".join(res["alternatives"].keys())
    # history + PDF
    checks = client.get(f"/api/patients/{pid}/safety-checks", headers=h).json()
    assert checks[0]["id"] == res["id"]
    pdf = client.get(f"/api/patients/{pid}/safety-checks/{res['id']}/report.pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert pdf.headers["content-type"] == "application/pdf"


def test_unknown_and_misspelled_names_not_analysed(client, user):
    r = client.post(f"/api/patients/{user['patient_id']}/safety-checks", headers=user["headers"],
                    json={"extra_medicines": ["Napa", "xyzzy", "Ecoprin"], "explain": False})
    assert r.status_code == 201
    res = r.json()
    assert [m["input"] for m in res["consolidated_medications"]] == ["Napa"]
    assert {u["input"] for u in res["unconfirmed_medicines"]} == {"xyzzy", "Ecoprin"}
    assert res["overall_status"] == "UNKNOWN_MEDICINE" and res["has_risk"] is True


def test_empty_check_rejected(client, user):
    r = client.post(f"/api/patients/{user['patient_id']}/safety-checks", headers=user["headers"], json={})
    assert r.status_code == 400


def test_check_and_report_private_to_owner(client, user, other_user):
    r = client.post(f"/api/patients/{user['patient_id']}/safety-checks", headers=user["headers"],
                    json={"extra_medicines": ["Napa", "Ace"], "explain": False})
    cid = r.json()["id"]
    assert any(d.get("ingredient") == "paracetamol" for d in r.json()["duplicate_therapy_alerts"])
    url = f"/api/patients/{user['patient_id']}/safety-checks/{cid}"
    assert client.get(url, headers=other_user["headers"]).status_code == 404
    assert client.get(url + "/report.pdf", headers=other_user["headers"]).status_code == 404
    # other user's own patient id + this check id
    url2 = f"/api/patients/{other_user['patient_id']}/safety-checks/{cid}"
    assert client.get(url2, headers=other_user["headers"]).status_code == 404


def test_medicine_endpoints(client, user):
    h = user["headers"]
    r = client.get("/api/medicines/resolve", params={"q": "Seclo 20mg"}, headers=h).json()
    assert r["product"]["brand_name"] == "Seclo"
    alts = client.get("/api/medicines/alternatives", params={"q": "Napa 500mg", "limit": 5}, headers=h).json()
    assert alts["status"] == "ok" and len(alts["alternatives"]) == 5
    assert all(a["dosage_form"] == "Tablet" and a["strength"] == "500 mg" for a in alts["alternatives"])
    s = client.get("/api/medicines/search", params={"q": "omeprazole", "strength": "20 mg",
                                                    "dosage_form": "capsule"}, headers=h).json()
    assert s["results"] and all(x["strength"] == "20 mg" for x in s["results"])
    assert client.get("/api/medicines/search", headers=h).status_code == 400
    mono = client.get("/api/medicines/monograph", params={"generic": "warfarin"}, headers=h).json()
    assert mono["generic_name"] == "Warfarin Sodium" and mono["monograph_link"].startswith("https://")
    assert client.get("/api/medicines/monograph", params={"generic": "notadrug"}, headers=h).status_code == 404
    assert client.get("/api/medicines/resolve", params={"q": "Napa"}).status_code == 401


def test_health_reports_database_failure(client, monkeypatch):
    import backend.app.main as main
    from backend.app.database.session import make_engine

    assert client.get("/api/health").json()["database"] == "ok"
    monkeypatch.setattr(main, "engine", make_engine("postgresql+psycopg://u:p@127.0.0.1:1/none?connect_timeout=1"))
    body = client.get("/api/health").json()
    assert body["status"] == "degraded" and body["database"] == "unavailable"


def test_alembic_migration_builds_schema(tmp_path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    cfg = Config("backend/alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    tables = set(inspect(create_engine(url)).get_table_names())
    assert {"users", "patients", "allergies", "conditions", "medications", "prescriptions",
            "prescription_items", "medical_reports", "safety_checks", "revoked_tokens"} <= tables
    command.downgrade(cfg, "base")


def test_timestamps_are_utc_aware(client, user):
    """SQLite drops time zones; API must still return explicit UTC times (found in E2E testing)."""
    r = client.post(f"/api/patients/{user['patient_id']}/safety-checks", headers=user["headers"],
                    json={"extra_medicines": ["Warfarin"], "explain": False})
    created = r.json()["created_at"]
    assert created.endswith("Z") or created.endswith("+00:00"), created
    med = r.json()["consolidated_medications"][0]
    assert med["brand"] is None          # matched by generic name: no brand invented


def test_confirmed_prescription_not_counted_twice(client, user):
    """Found in manual testing: active meds (copied from a confirmed prescription) + the same
    prescription selected produced false duplicate-therapy alerts."""
    h, pid = user["headers"], user["patient_id"]
    rx = client.post(f"/api/patients/{pid}/prescriptions/text", headers=h,
                     json={"text": "Tab. Ibuprofen 400mg 1+0+1\nCap. Moxacil 500mg 1+1+1"}).json()
    base = f"/api/patients/{pid}/prescriptions/{rx['id']}"
    client.put(f"{base}/review", headers=h, json={"items": [{"id": i["id"], "confirmed": True} for i in rx["items"]]})
    assert client.post(f"{base}/confirm", headers=h).status_code == 200
    r = client.post(f"/api/patients/{pid}/safety-checks", headers=h,
                    json={"include_active_medications": True, "prescription_id": rx["id"], "explain": False})
    res = r.json()
    assert len(res["consolidated_medications"]) == 2
    assert res["duplicate_therapy_alerts"] == []
