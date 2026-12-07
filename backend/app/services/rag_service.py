"""Retrieval-Augmented Generation over the bundled generic.csv monographs.

Pipeline
  1. Ingestion      generic.csv rows (1,711 generics)
  2. Cleaning       HTML -> plain text, hidden preview duplicates removed (rxlens_text.clean_html)
  3. Normalization  one document per (generic, section); sections: interaction,
                    contraindications, precautions
  4. Chunking       ~700-character chunks on sentence boundaries, 1-sentence overlap
  5. Embeddings     all-MiniLM-L6-v2 (ONNX, via ChromaDB) or offline hashing fallback
  6. Vector store   ChromaDB persistent collection (CHROMA_DIR)
  7. Retrieval      semantic search, filtered to the drugs being asked about
  8. Selection      keep only chunks that actually mention the other drug / its class
  9. Generation     Gemini answers ONLY from the numbered excerpts and must cite [n];
                    without a key an extractive answer (the excerpts themselves) is returned
 10. References     every answer lists generic name, section and monograph link

What this is NOT: the monographs are product information text, not a graded DDI
database. A retrieved mention is shown as evidence text; it is never turned into a
"Major/Moderate" severity, and when nothing relevant is retrieved the answer is
"insufficient evidence".
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Any

from backend.app.core.config import get_settings
from backend.app.services import gemini_client
from rxlens_text import clean_html, contains_word, find_sentences, split_ingredients

log = logging.getLogger("rxlens.rag")

SECTIONS = {
    "interaction": "interaction description",
    "contraindications": "contraindications description",
    "precautions": "precautions description",
}
CHUNK_CHARS = 700
SOURCE_LABEL = "generic.csv monograph (bundled dataset)"


# ---------------------------------------------------------------- embeddings
class HashEmbeddingFunction:
    """Offline, deterministic bag-of-words hashing embeddings (no model download).

    Lower quality than sentence embeddings; used in tests and when the ONNX model
    cannot be downloaded. Implements ChromaDB's EmbeddingFunction protocol.
    """

    DIM = 512

    def __init__(self) -> None:
        pass

    def __call__(self, input):  # noqa: A002 - name required by ChromaDB
        return [self._embed(text) for text in input]

    def _embed(self, text: str) -> list[float]:
        vec = [0.0] * self.DIM
        words = re.findall(r"[a-z0-9]+", (text or "").lower())
        grams = words + [f"{a}_{b}" for a, b in zip(words, words[1:])]
        for g in grams:
            h = int(hashlib.md5(g.encode()).hexdigest(), 16)
            vec[h % self.DIM] += 1.0 if (h >> 9) & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_query(self, input):  # noqa: A002
        return self(input)

    @staticmethod
    def name() -> str:
        return "rxlens_hash"

    def get_config(self) -> dict:
        return {}

    @staticmethod
    def build_from_config(config: dict) -> "HashEmbeddingFunction":
        return HashEmbeddingFunction()

    def is_legacy(self) -> bool:
        return False

    def default_space(self) -> str:
        return "cosine"

    def supported_spaces(self) -> list[str]:
        return ["cosine"]

    @staticmethod
    def validate_config(config: dict) -> None:
        return None

    def validate_config_update(self, old_config: dict, new_config: dict) -> None:
        return None


def _embedding_function(backend: str):
    if backend == "hash":
        return HashEmbeddingFunction()
    from chromadb.utils import embedding_functions

    return embedding_functions.DefaultEmbeddingFunction()  # all-MiniLM-L6-v2 (ONNX)


# ------------------------------------------------------------------ chunking
def chunk_text(text: str, max_chars: int = CHUNK_CHARS) -> list[str]:
    """Split on sentence / list boundaries into chunks of at most ~max_chars,
    repeating the last sentence of a chunk at the start of the next (overlap)."""
    pieces = [p.strip() for p in re.split(r"(?<=[.;:])\s+|\n", text or "") if p.strip()]
    chunks: list[str] = []
    current: list[str] = []
    for piece in pieces:
        while len(piece) > max_chars:              # very long sentence: hard split
            chunks.append(piece[:max_chars])
            piece = piece[max_chars:]
        if current and len(" ".join(current)) + len(piece) + 1 > max_chars:
            chunks.append(" ".join(current))
            current = [current[-1]] if len(current[-1]) < max_chars // 2 else []
        current.append(piece)
    if current:
        chunks.append(" ".join(current))
    return chunks


def build_documents(gen_df) -> tuple[list[str], list[str], list[dict]]:
    ids, docs, metas = [], [], []
    for _, row in gen_df.iterrows():
        name = str(row.get("generic name") or "").strip()
        if not name:
            continue
        ingredients = split_ingredients(name)
        key = " + ".join(sorted(ingredients))
        link = row.get("monograph link")
        link = str(link) if isinstance(link, str) else ""
        for section, column in SECTIONS.items():
            text = clean_html(row.get(column))
            if len(text) < 20:
                continue
            for i, chunk in enumerate(chunk_text(text)):
                ids.append(f"g{row.get('generic id')}-{section}-{i}")
                docs.append(chunk)
                metas.append({
                    "generic_name": name,
                    "ingredient_key": key,
                    "section": section,
                    "monograph_link": link,
                    "chunk": i,
                })
    return ids, docs, metas


# ----------------------------------------------------------------- the store
class ClinicalRAG:
    def __init__(self, persist_dir: str | None = None, backend: str | None = None) -> None:
        settings = get_settings()
        self.persist_dir = str(persist_dir or settings.chroma_dir)
        self.backend = (backend or settings.embedding_backend or "onnx").lower()
        self.collection_name = f"rxlens_monographs_{self.backend}"
        self._collection = None

    @property
    def collection(self):
        if self._collection is None:
            import chromadb

            client = chromadb.PersistentClient(path=self.persist_dir)
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                embedding_function=_embedding_function(self.backend),
                metadata={"hnsw:space": "cosine", "source": SOURCE_LABEL},
            )
        return self._collection

    def count(self) -> int:
        try:
            return self.collection.count()
        except Exception as exc:  # corrupt / missing store
            log.warning("RAG store unavailable: %s", exc)
            return 0

    def is_ready(self) -> bool:
        return self.count() > 0

    def ingest(self, gen_df, batch_size: int = 256, limit: int | None = None) -> int:
        ids, docs, metas = build_documents(gen_df)
        if limit:
            ids, docs, metas = ids[:limit], docs[:limit], metas[:limit]
        for start in range(0, len(ids), batch_size):
            end = start + batch_size
            self.collection.upsert(ids=ids[start:end], documents=docs[start:end], metadatas=metas[start:end])
            log.info("RAG ingest %d/%d", min(end, len(ids)), len(ids))
        return len(ids)

    # ------------------------------------------------------------ retrieval
    def retrieve(self, query: str, ingredient_keys: list[str] | None = None,
                 sections: list[str] | None = None, k: int = 6) -> list[dict[str, Any]]:
        if not self.is_ready():
            return []
        clauses = []
        if ingredient_keys:
            clauses.append({"ingredient_key": {"$in": ingredient_keys}})
        if sections:
            clauses.append({"section": {"$in": sections}})
        where = None
        if len(clauses) == 1:
            where = clauses[0]
        elif clauses:
            where = {"$and": clauses}
        res = self.collection.query(query_texts=[query], n_results=k, where=where)
        hits = []
        for doc, meta, dist, id_ in zip(res["documents"][0], res["metadatas"][0],
                                        res["distances"][0], res["ids"][0]):
            hits.append({"id": id_, "text": doc, "distance": round(float(dist), 4), **meta})
        return hits

    # ----------------------------------------------------------- generation
    @staticmethod
    def _citations(hits: list[dict]) -> list[dict]:
        return [{
            "n": i + 1,
            "generic_name": h["generic_name"],
            "section": h["section"],
            "monograph_link": h.get("monograph_link") or None,
            "excerpt": h["text"],
            "source": SOURCE_LABEL,
        } for i, h in enumerate(hits)]

    def _generate(self, question: str, hits: list[dict], focus_terms: list[str]) -> dict[str, Any]:
        citations = self._citations(hits)
        if gemini_client.is_available():
            evidence = "\n".join(f"[{c['n']}] ({c['generic_name']}, {c['section']}): {c['excerpt']}"
                                 for c in citations)
            prompt = (
                "You are a clinical decision-support assistant for pharmacists in Bangladesh.\n"
                "Answer the question using ONLY the numbered monograph excerpts below. Cite every "
                "statement with its excerpt number like [1]. Do not use outside knowledge, do not "
                "invent severity grades, doses or mechanisms. If the excerpts do not answer the "
                "question, reply exactly: INSUFFICIENT_EVIDENCE\n\n"
                f"Excerpts:\n{evidence}\n\nQuestion: {question}\nAnswer (max 120 words):"
            )
            try:
                text = gemini_client.generate_grounded_text(prompt)
            except Exception as exc:
                log.warning("Gemini generation failed: %s", type(exc).__name__)
                text = None
            if text is not None:
                cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
                valid = cited and cited.issubset({c["n"] for c in citations})
                if "INSUFFICIENT_EVIDENCE" in text or not valid:
                    return {"status": "insufficient_evidence", "mode": "gemini-grounded",
                            "answer": "The retrieved monograph text does not answer this question.",
                            "citations": citations}
                return {"status": "grounded", "mode": "gemini-grounded", "answer": text,
                        "citations": [c for c in citations if c["n"] in cited]}
        # Offline / fallback: show the relevant sentences themselves (no AI wording).
        sentences = []
        for c in citations:
            for term in focus_terms:
                for s in find_sentences(c["excerpt"], term, 2):
                    entry = f"{s} [{c['n']}]"
                    if entry not in sentences:
                        sentences.append(entry)
        answer = " ".join(sentences) if sentences else " ".join(f"{c['excerpt'][:300]} [{c['n']}]" for c in citations[:2])
        return {"status": "grounded", "mode": "extractive",
                "answer": answer, "citations": citations,
                "note": "AI summary disabled (GEMINI_API_KEY not set); showing retrieved text."}

    def explain_pair(self, ingredient_a: str, ingredient_b: str,
                     search_terms_b: list[str] | None = None,
                     search_terms_a: list[str] | None = None,
                     class_labels: dict[str, str] | None = None) -> dict[str, Any]:
        """Retrieve monograph evidence about A + B and produce a grounded explanation.

        class_labels (e.g. {"nabumetone": "an NSAID"}) come from the curated class table and
        are stated in the question, so an excerpt that names the class ("NSAIDs") can be used.
        """
        result_base = {"ingredients": [ingredient_a, ingredient_b]}
        if not self.is_ready():
            return {**result_base, "status": "rag_index_not_built", "mode": None,
                    "answer": "The evidence index has not been built yet (run: python -m backend.app.cli ingest-rag).",
                    "citations": []}
        terms_b = search_terms_b or [ingredient_b]
        terms_a = search_terms_a or [ingredient_a]
        hits = self.retrieve(f"interaction between {ingredient_a} and {ingredient_b}",
                             ingredient_keys=[ingredient_a, ingredient_b],
                             sections=["interaction", "precautions"], k=8)
        relevant = []
        for h in hits:
            other_terms = terms_b if h["ingredient_key"] == ingredient_a else terms_a
            if any(contains_word(h["text"], t) for t in other_terms):
                relevant.append(h)
        if not relevant:
            return {**result_base, "status": "insufficient_evidence", "mode": None,
                    "answer": (f"No monograph text in the bundled data mentions {ingredient_a} together "
                               f"with {ingredient_b}. This is NOT evidence that the combination is safe."),
                    "citations": [], "retrieved": len(hits)}
        labels = class_labels or {}

        def named(ing: str) -> str:
            return f"{ing} ({labels[ing]})" if ing in labels else ing

        question = (f"What do the monographs say about using {named(ingredient_a)} "
                    f"with {named(ingredient_b)}?")
        out = self._generate(question, relevant[:4], terms_a + terms_b)
        return {**result_base, **out}

    def answer_question(self, question: str, ingredients: list[str] | None = None) -> dict[str, Any]:
        if not self.is_ready():
            return {"status": "rag_index_not_built", "answer": "Evidence index not built.", "citations": []}
        keys = [" + ".join(sorted(split_ingredients(i))) for i in (ingredients or []) if i.strip()]
        hits = self.retrieve(question, ingredient_keys=keys or None, k=5)
        hits = [h for h in hits if h["distance"] <= 0.75] if self.backend == "onnx" else hits
        if not hits:
            return {"status": "insufficient_evidence", "mode": None,
                    "answer": "No sufficiently relevant monograph text was found.", "citations": []}
        terms = [w for w in re.findall(r"[a-zA-Z]{5,}", question)][:6]
        return self._generate(question, hits, terms)


_rag: ClinicalRAG | None = None


def get_rag() -> ClinicalRAG:
    global _rag
    if _rag is None:
        _rag = ClinicalRAG()
    return _rag


def reset_rag_singleton() -> None:
    global _rag
    _rag = None
