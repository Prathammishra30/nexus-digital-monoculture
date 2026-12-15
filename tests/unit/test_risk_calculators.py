"""Unit Tests for Risk Calculators.

Verifies instantiation and basic interface contracts of concentration and risk calculators.
"""

from risk_engine.concentration.hhi import HerfindahlHirschmanCalculator
from risk_engine.concentration.monoculture_index import MonocultureIndexCalculator
from risk_engine.maintainer.maintainer_risk import MaintainerRiskCalculator
from risk_engine.blast_radius.calculator import BlastRadiusCalculator
from risk_engine.simulation.failure_simulator import FailureSimulator
from risk_engine.simulation.diversification import DiversificationRecommender
from risk_engine.temporal.monoculture_velocity import MonocultureVelocityCalculator


def test_risk_calculator_instantiations():
    """Verify all risk calculator classes can be instantiated."""
    hhi = HerfindahlHirschmanCalculator()
    mono = MonocultureIndexCalculator()
    maintainer = MaintainerRiskCalculator()
    blast = BlastRadiusCalculator()
    sim = FailureSimulator()
    div = DiversificationRecommender()
    vel = MonocultureVelocityCalculator()

    assert hhi is not None
    assert mono is not None
    assert maintainer is not None
    assert blast is not None
    assert sim is not None
    assert div is not None
    assert vel is not None


def test_hhi_base_contract():
    """Verify HHI calculator default return conforms to contract."""
    hhi = HerfindahlHirschmanCalculator()
    score = hhi.calculate_hhi([50.0, 50.0])
    assert isinstance(score, float)
