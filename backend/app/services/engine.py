"""Single shared instances of the existing RxLens engines (loaded once, ~2 s)."""

from __future__ import annotations

from functools import lru_cache

from backend.app.core.config import get_settings
from rxlens_core import RxLensMedicineEngine
from rxlens_ddi import RxLensDDIEngine


@lru_cache
def get_core() -> RxLensMedicineEngine:
    s = get_settings()
    return RxLensMedicineEngine(s.medicine_csv or None, s.generic_csv or None)


@lru_cache
def get_ddi() -> RxLensDDIEngine:
    return RxLensDDIEngine(get_core())
