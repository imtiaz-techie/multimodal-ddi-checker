"""Medicine catalog: search, resolve, monographs and price-ranked alternatives.

These endpoints only read the public bundled datasets, but still require login so
the API is not an open scraping endpoint.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.deps import get_current_user
from backend.app.services.engine import get_core

router = APIRouter(prefix="/api/medicines", tags=["medicines"], dependencies=[Depends(get_current_user)])


@router.get("/search")
def search(q: str = Query("", max_length=100), strength: str | None = Query(None, max_length=50),
           dosage_form: str | None = Query(None, max_length=60), limit: int = Query(25, ge=1, le=100)):
    if not q.strip() and not strength and not dosage_form:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Give a name, strength or dosage form to search.")
    return {"results": get_core().search_medicines(q, strength=strength, dosage_form=dosage_form, limit=limit)}


@router.get("/resolve")
def resolve(q: str = Query(..., min_length=1, max_length=200), dosage_form: str | None = Query(None, max_length=60)):
    res = get_core().resolve_product(q, dosage_form=dosage_form)
    return res


@router.get("/alternatives")
def alternatives(q: str = Query(..., min_length=1, max_length=200), strength: str | None = Query(None, max_length=50),
                 dosage_form: str | None = Query(None, max_length=60), limit: int = Query(5, ge=1, le=30)):
    return get_core().get_alternatives(q, limit=limit, strength=strength, dosage_form=dosage_form)


@router.get("/monograph")
def monograph(generic: str = Query(..., min_length=2, max_length=200)):
    mono = get_core().get_monograph(generic)
    if mono is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No monograph for this generic in the dataset.")
    return mono
