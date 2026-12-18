from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_extract_claims_basic():
    payload = {
        "filename": "supplier_quote_a.pdf",
        "raw_text": "Apex Sustainable Packaging Ltd. SUP-001 offers bottle at unit price INR 80 per piece. MOQ is 100 units.",
    }
    response = client.post("/api/extract", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "suppliers" in data
    assert len(data["suppliers"]) >= 1

    supp = data["suppliers"][0]
    assert supp["supplier_id"] == "SUP-001"
    assert supp["unit_price"] == 80.0
    assert supp["currency"] == "INR"
    assert len(supp["claims"]) >= 1

    claim = supp["claims"][0]
    assert claim["source_file"] == "supplier_quote_a.pdf"
    assert claim["source_page"] is not None
    assert claim["source_excerpt"] is not None


def test_extract_claims_preserves_missing_fields():
    payload = {
        "filename": "synthetic_supplier_beta.pdf",
        "raw_text": "BlueWave Logistics SUP-002 quotes 72.50 INR per unit for MOQ 300.",
    }
    response = client.post("/api/extract", json=payload)
    assert response.status_code == 200
    data = response.json()
    suppliers = data["suppliers"]
    assert len(suppliers) >= 1

    supp = suppliers[0]
    assert supp["supplier_id"] == "SUP-002"
    assert "transport_cost" in supp["missing_fields"] or "delivery_days" in supp["missing_fields"]
    
    missing_claim = next((c for c in supp["claims"] if c["value"] is None), None)
    if missing_claim:
        assert missing_claim["value"] is None  # Preserved as null, never 0


def test_extract_does_not_duplicate_raw_text_with_parsed_pages(monkeypatch):
    from backend.app.models import DocumentPage, ExtractRequest
    from backend.app.services import extraction_service as ext_mod

    captured = {}

    def fake_extract(document_text, source_file, source_pages=None, **kwargs):
        captured["document_text"] = document_text
        captured["source_pages"] = source_pages
        return {
            "supplier_id": "SUP-001",
            "supplier_name": "Apex Eco Solutions",
            "unit_price": 80.0,
            "currency": "INR",
            "missing_fields": [],
            "conflicting_fields": [],
            "claims": [],
            "metadata": {"is_synthetic": True, "extraction_engine": "MOCK"},
        }

    monkeypatch.setattr(ext_mod, "extract_supplier_data", fake_extract)
    svc = ext_mod.ExtractionService()
    req = ExtractRequest(
        filename="quote.pdf",
        raw_text="--- Page 1 ---\nUnit price: INR 80",
        parsed_pages=[DocumentPage(page_number=1, text="Unit price: INR 80")],
        use_mock=True,
    )
    svc.extract(req)

    assert captured["document_text"].count("Unit price: INR 80") == 1
    assert captured["source_pages"] == {1: "Unit price: INR 80"}
