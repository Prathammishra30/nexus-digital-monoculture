"""Independently checked register concentration denominators."""

import pytest

from discovery_engine.institution_register import load_sample_register_into_memory
from graph import snapshot_from_store
from risk_engine.concentration import HerfindahlHirschmanCalculator, RegisterConcentrationAnalyzer


def test_sample_concentration_and_critical_vendor_share():
    store, _ = load_sample_register_into_memory()
    analyzer = RegisterConcentrationAnalyzer(snapshot_from_store(store))
    categories = {result.service_category: result for result in analyzer.hhi_by_service_category()}
    assert categories["CBS"].denominator == 25
    assert categories["CBS"].hhi == pytest.approx(52**2 + 48**2)
    assert categories["UPI"].denominator == 18
    assert categories["UPI"].hhi == pytest.approx((100 * 12 / 18)**2 + (100 * 6 / 18)**2)
    assert all(0 <= result.hhi <= 10_000 for result in categories.values())
    assert analyzer.critical_service_percentage_on_vendor("vendor:shared-tsp-c") == pytest.approx((12, 49, 1200 / 49))
    assert len(analyzer.institution_direct_dependency_counts()) == 25


@pytest.mark.parametrize("shares", [[], [50, 30], [100, -1], [True, 99], [float('nan'), 100]])
def test_hhi_rejects_invalid_allocations(shares):
    with pytest.raises(ValueError):
        HerfindahlHirschmanCalculator().calculate_hhi(shares)


def test_hhi_worked_example():
    assert HerfindahlHirschmanCalculator().calculate_hhi([50.0, 30.0, 20.0]) == 3800
