"""Shared fixtures for the engine (root module) tests."""

import pytest

from rxlens_core import RxLensMedicineEngine
from rxlens_ddi import RxLensDDIEngine


@pytest.fixture(scope="session")
def core():
    # Loads the real bundled datasets once per test session (~2 s).
    return RxLensMedicineEngine()


@pytest.fixture(scope="session")
def ddi(core):
    return RxLensDDIEngine(core)


@pytest.fixture()
def phr_ui(core, tmp_path):
    """PHR UI that writes to a temporary file instead of the real data/phr_records.json."""
    from phr_ui import RxLensPHRUI

    return RxLensPHRUI(engine=core, phr_path=tmp_path / "phr.json")
