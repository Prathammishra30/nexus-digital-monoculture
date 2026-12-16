"""NEXUS Herfindahl-Hirschman Index (HHI) Calculator.

Implements structural market concentration calculations for software ecosystems:
HHI = sum(s_i^2) where s_i is the percentage share of entity i.

Legacy descriptive bands are retained for compatibility. They are not an
RBI risk classification or an estimate of outage probability.
"""

from typing import Dict, List, Tuple
import math


class HerfindahlHirschmanCalculator:
    """Calculates Herfindahl-Hirschman Index (HHI) across distribution shares."""

    def calculate_hhi(self, shares: List[float]) -> float:
        """Calculate raw HHI score from percentage market/dependency shares.

        Args:
            shares: List of percentage shares summing to ~100.0 (e.g. [50.0, 30.0, 20.0]).

        Returns:
            float: HHI score ranging between 0 and 10,000.
        """
        if not shares:
            raise ValueError("HHI requires at least one allocation share")
        if any(not isinstance(share, (int, float)) or isinstance(share, bool) or not math.isfinite(share) or share < 0 for share in shares):
            raise ValueError("HHI shares must be non-negative numbers")
        total = float(sum(shares))
        if abs(total - 100.0) > 1e-9:
            raise ValueError("HHI percentage shares must sum to 100")
        return float(sum(float(share) ** 2 for share in shares))

    def categorize_concentration(self, hhi_score: float) -> str:
        """Categorize HHI using legacy descriptive bands.

        Returns:
            str: 'low', 'moderate', or 'high'.
        """
        if not 0 <= hhi_score <= 10_000:
            raise ValueError("HHI must be between 0 and 10000")
        if hhi_score < 1_500:
            return "low"
        if hhi_score <= 2_500:
            return "moderate"
        return "high"
