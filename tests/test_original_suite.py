"""Runs the original test_rxlens.run_all_tests() under pytest, unchanged.

The original script writes the PHR JSON file; here it is redirected to a temporary
file so real patient data is never overwritten by a test run.
"""

import phr_ui


def test_original_run_all_tests(tmp_path, monkeypatch):
    monkeypatch.setattr(phr_ui, "DEFAULT_PHR_PATH", tmp_path / "phr_records.json")
    import test_rxlens

    test_rxlens.run_all_tests()
