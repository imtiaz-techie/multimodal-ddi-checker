"""Prescription workflow: upload / text -> OCR -> review -> confirm, plus file validation.

Image and scanned-PDF OCR tests generate a real prescription image with Pillow and
run Tesseract on it; they are skipped (and reported as skipped) if Tesseract is absent.
"""

import io

import pytest
from PIL import Image, ImageDraw, ImageFont

from rxlens_ocr import ocr_available

needs_tesseract = pytest.mark.skipif(not ocr_available(), reason="Tesseract OCR not installed")

RX_TEXT = "Rx\nTab. Napa 500mg 1+0+1 x 5 days\nCap. Seclo 20mg 0+1+0\nAdv: drink water\nqwerty blah"


def _font(size=44):
    for name in ("arial.ttf", "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def make_prescription_png(lines=("Tab. Napa 500mg 1+0+1", "Cap. Seclo 20mg 0+1+0")) -> bytes:
    img = Image.new("RGB", (1400, 120 + 90 * len(lines)), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((60, 60 + 90 * i), line, fill="black", font=_font())
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _create_text_rx(client, user, text=RX_TEXT):
    r = client.post(f"/api/patients/{user['patient_id']}/prescriptions/text", headers=user["headers"],
                    json={"text": text, "prescriber": "Dr. Test"})
    assert r.status_code == 201, r.text
    return r.json()


def test_text_prescription_extraction_and_review_required(client, user):
    rx = _create_text_rx(client, user)
    assert rx["status"] == "needs_review"
    names = [i["medicine_query"] for i in rx["items"]]
    assert names == ["Napa", "Seclo", "qwerty blah"]   # instruction line dropped, unclear line kept
    unclear = rx["items"][2]
    assert unclear["kind"] == "uncertain" and unclear["excluded"] is True
    assert all(not i["confirmed"] for i in rx["items"])


def test_confirm_blocked_until_every_item_reviewed(client, user):
    rx = _create_text_rx(client, user)
    base = f"/api/patients/{user['patient_id']}/prescriptions/{rx['id']}"
    r = client.post(f"{base}/confirm", headers=user["headers"])
    assert r.status_code == 422 and r.json()["detail"]["pending_items"]


def test_safety_check_refuses_unconfirmed_prescription(client, user):
    rx = _create_text_rx(client, user)
    r = client.post(f"/api/patients/{user['patient_id']}/safety-checks", headers=user["headers"],
                    json={"prescription_id": rx["id"], "include_active_medications": False})
    assert r.status_code == 409


def test_review_edit_rematches_and_confirm_creates_medications(client, user):
    h = user["headers"]
    rx = _create_text_rx(client, user, "Tab. Napa 500mg 1+0+1\nCap. Sec1o 20mg 0+1+0")
    base = f"/api/patients/{user['patient_id']}/prescriptions/{rx['id']}"
    napa, seclo = rx["items"]
    assert seclo["needs_review"] is True
    r = client.put(f"{base}/review", headers=h, json={"items": [
        {"id": seclo["id"], "medicine_query": "Seclo"},          # user corrects the OCR spelling
        {"id": napa["id"], "confirmed": True},
        {"medicine_query": "Ecosprin", "strength": "75mg", "confirmed": True},  # user adds a missed line
    ]})
    assert r.status_code == 200, r.text
    items = {i["medicine_query"]: i for i in r.json()["items"]}
    assert items["Seclo"]["match_status"] == "exact" and items["Seclo"]["confirmed"] is False
    client.put(f"{base}/review", headers=h, json={"items": [{"id": items["Seclo"]["id"], "confirmed": True}]})
    r = client.post(f"{base}/confirm", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    meds = client.get(f"/api/patients/{user['patient_id']}/medications", headers=h).json()
    assert {m["name"] for m in meds} == {"Napa", "Seclo", "Ecosprin"}
    assert all(m["source"] == "prescription" for m in meds)
    assert client.post(f"{base}/confirm", headers=h).status_code == 409


def test_upload_rejects_wrong_type_empty_and_oversized(client, user, monkeypatch):
    url = f"/api/patients/{user['patient_id']}/prescriptions/upload"
    h = user["headers"]
    r = client.post(url, headers=h, files={"file": ("rx.png", io.BytesIO(b"MZ\x90\x00 not an image"), "image/png")})
    assert r.status_code == 415          # extension/content-type lie detected by magic bytes
    r = client.post(url, headers=h, files={"file": ("rx.png", io.BytesIO(b""), "image/png")})
    assert r.status_code == 400
    from backend.app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    r = client.post(url, headers=h, files={"file": ("rx.png", io.BytesIO(make_prescription_png()), "image/png")})
    assert r.status_code == 413


def test_corrupt_image_reports_failure_not_crash(client, user):
    url = f"/api/patients/{user['patient_id']}/prescriptions/upload"
    bad_png = b"\x89PNG\r\n\x1a\n" + b"garbage" * 20
    r = client.post(url, headers=user["headers"], files={"file": ("rx.png", io.BytesIO(bad_png), "image/png")})
    assert r.status_code == 201
    assert r.json()["status"] == "failed" and r.json()["error"]


@needs_tesseract
def test_png_upload_runs_tesseract_ocr(client, user):
    url = f"/api/patients/{user['patient_id']}/prescriptions/upload"
    r = client.post(url, headers=user["headers"],
                    files={"file": ("rx.png", io.BytesIO(make_prescription_png()), "image/png")})
    assert r.status_code == 201, r.text
    rx = r.json()
    assert rx["ocr_engine"] == "tesseract"          # no GEMINI_API_KEY -> offline engine
    assert rx["status"] == "needs_review"
    names = [i["medicine_query"].lower() for i in rx["items"]]
    assert "napa" in names and "seclo" in names, rx["raw_text"]
    assert all(i["ocr_confidence"] is not None for i in rx["items"])
    file = client.get(f"/api/patients/{user['patient_id']}/prescriptions/{rx['id']}/file", headers=user["headers"])
    assert file.status_code == 200 and file.content.startswith(b"\x89PNG")


@needs_tesseract
def test_jpeg_upload(client, user):
    img = Image.open(io.BytesIO(make_prescription_png(("Tab. Napa 500mg 1+0+1",))))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=92)
    r = client.post(f"/api/patients/{user['patient_id']}/prescriptions/upload", headers=user["headers"],
                    files={"file": ("rx.jpg", io.BytesIO(buf.getvalue()), "image/jpeg")})
    assert r.status_code == 201
    assert "napa" in [i["medicine_query"].lower() for i in r.json()["items"]]


def test_digital_pdf_uses_text_layer(client, user):
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 750, "Tab. Napa 500mg 1+0+1")
    c.drawString(72, 730, "Cap. Seclo 20mg 0+1+0")
    c.save()
    r = client.post(f"/api/patients/{user['patient_id']}/prescriptions/upload", headers=user["headers"],
                    files={"file": ("rx.pdf", io.BytesIO(buf.getvalue()), "application/pdf")})
    assert r.status_code == 201, r.text
    rx = r.json()
    assert rx["ocr_engine"] == "pdf-text-layer" and rx["input_type"] == "pdf"
    assert [i["medicine_query"] for i in rx["items"]] == ["Napa", "Seclo"]


@needs_tesseract
def test_scanned_pdf_is_ocrd(client, user):
    img = Image.open(io.BytesIO(make_prescription_png()))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PDF", resolution=150)
    r = client.post(f"/api/patients/{user['patient_id']}/prescriptions/upload", headers=user["headers"],
                    files={"file": ("scan.pdf", io.BytesIO(buf.getvalue()), "application/pdf")})
    assert r.status_code == 201, r.text
    rx = r.json()
    assert rx["ocr_engine"] == "tesseract"
    assert "napa" in [i["medicine_query"].lower() for i in rx["items"]], rx["raw_text"]


def test_gemini_selected_when_key_present_and_falls_back_on_error(client, user, monkeypatch):
    from backend.app.services import gemini_client, ocr_service

    monkeypatch.setattr(gemini_client, "is_available", lambda: True)
    monkeypatch.setattr(gemini_client, "transcribe_prescription", lambda d, m: "Tab. Napa 500mg 1+0+1")
    out = ocr_service.extract_text(make_prescription_png(), "image/png")
    assert out["engine"] == "gemini-vision" and "Napa" in out["text"]

    def boom(d, m):
        raise ConnectionError("network down")
    monkeypatch.setattr(gemini_client, "transcribe_prescription", boom)
    if ocr_available():
        out = ocr_service.extract_text(make_prescription_png(), "image/png")
        assert out["engine"] == "tesseract (fallback)"
    else:
        with pytest.raises(ocr_service.OCRFailed):
            ocr_service.extract_text(make_prescription_png(), "image/png")


def test_confirm_warns_when_medicine_already_active(client, user):
    """Found in manual testing: confirming the same prescription twice listed every medicine twice."""
    h, pid = user["headers"], user["patient_id"]

    def make_rx():
        rx = _create_text_rx(client, user, "Tab. Prosan 50mg 1+0+1\nCap. Zif CI 1+0+0")
        base = f"/api/patients/{pid}/prescriptions/{rx['id']}"
        client.put(f"{base}/review", headers=h, json={"items": [{"id": i["id"], "confirmed": True} for i in rx["items"]]})
        return base

    assert client.post(f"{make_rx()}/confirm", headers=h).status_code == 200
    second = make_rx()
    r = client.post(f"{second}/confirm", headers=h)
    assert r.status_code == 409
    assert {a["medicine"] for a in r.json()["detail"]["already_active"]} == {"Prosan", "Zif CI"}
    assert client.post(f"{second}/confirm?on_existing=skip", headers=h).status_code == 200
    meds = client.get(f"/api/patients/{pid}/medications?status_filter=active", headers=h).json()
    assert len(meds) == 2                       # not 4

    third = make_rx()
    assert client.post(f"{third}/confirm?on_existing=add", headers=h).status_code == 200
    assert len(client.get(f"/api/patients/{pid}/medications?status_filter=active", headers=h).json()) == 4
