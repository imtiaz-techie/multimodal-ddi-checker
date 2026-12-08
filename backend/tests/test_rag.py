"""RAG pipeline: chunking, ingestion, retrieval, grounding and Gemini handling (mocked)."""

from backend.app.services import gemini_client
from backend.app.services.rag_service import ClinicalRAG, chunk_text


def test_chunking_respects_size_and_overlaps():
    text = " ".join(f"Sentence number {i} talks about warfarin." for i in range(60))
    chunks = chunk_text(text, max_chars=200)
    assert len(chunks) > 5 and all(len(c) <= 200 for c in chunks)
    last_of_first = chunks[0].split(". ")[-1]
    assert last_of_first.rstrip(".") in chunks[1]


def test_not_built_index_reports_status(tmp_path):
    rag = ClinicalRAG(str(tmp_path / "empty"), "hash")
    out = rag.explain_pair("warfarin", "ibuprofen")
    assert out["status"] == "rag_index_not_built"


def test_grounded_evidence_with_citations(rag_index):
    out = rag_index.explain_pair("omeprazole", "clopidogrel", ["clopidogrel", "antiplatelet"],
                                 ["omeprazole", "proton pump inhibitor"])
    assert out["status"] == "grounded" and out["mode"] == "extractive"
    assert out["citations"] and out["citations"][0]["generic_name"].startswith("Clopidogrel")
    assert out["citations"][0]["monograph_link"].startswith("https://")
    assert "[1]" in out["answer"]


def test_insufficient_evidence_is_never_safe(rag_index):
    out = rag_index.explain_pair("warfarin", "ibuprofen", ["ibuprofen", "NSAID"], ["warfarin", "anticoagulant"])
    assert out["status"] == "insufficient_evidence"
    assert "NOT evidence that the combination is safe" in out["answer"]
    assert out["citations"] == []


def test_gemini_answer_must_cite_retrieved_excerpts(rag_index, monkeypatch):
    monkeypatch.setattr(gemini_client, "is_available", lambda: True)
    monkeypatch.setattr(gemini_client, "generate_grounded_text",
                        lambda prompt: "Omeprazole may reduce clopidogrel's antiplatelet effect [1].")
    out = rag_index.explain_pair("omeprazole", "clopidogrel", ["clopidogrel"], ["omeprazole"])
    assert out["mode"] == "gemini-grounded" and out["status"] == "grounded"
    assert [c["n"] for c in out["citations"]] == [1]

    # an answer citing an excerpt that was never retrieved is rejected
    monkeypatch.setattr(gemini_client, "generate_grounded_text", lambda prompt: "Something [9].")
    assert rag_index.explain_pair("omeprazole", "clopidogrel", ["clopidogrel"], ["omeprazole"])["status"] \
        == "insufficient_evidence"
    # an answer with no citation at all is rejected
    monkeypatch.setattr(gemini_client, "generate_grounded_text", lambda prompt: "It is fine.")
    assert rag_index.explain_pair("omeprazole", "clopidogrel", ["clopidogrel"], ["omeprazole"])["status"] \
        == "insufficient_evidence"


def test_gemini_failure_falls_back_to_extractive(rag_index, monkeypatch):
    def boom(prompt):
        raise TimeoutError
    monkeypatch.setattr(gemini_client, "is_available", lambda: True)
    monkeypatch.setattr(gemini_client, "generate_grounded_text", boom)
    out = rag_index.explain_pair("omeprazole", "clopidogrel", ["clopidogrel"], ["omeprazole"])
    assert out["mode"] == "extractive" and out["citations"]


def test_missing_api_key_means_no_gemini():
    assert gemini_client.is_available() is False


def test_rag_query_endpoint(client, user, rag_index):
    r = client.post("/api/rag/query", headers=user["headers"],
                    json={"question": "Which drugs interact with clopidogrel?", "ingredients": ["clopidogrel"]})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("grounded", "insufficient_evidence")
    if body["status"] == "grounded":
        assert all(c["generic_name"].lower().startswith("clopidogrel") for c in body["citations"])
