"""The single matching formula shared by matching, snapshots and Copilot.

Semantic similarity and skill compatibility are combined with fixed 70/30
weights. Copilot must reuse this function rather than restating the formula, so
scores it explains can never drift from the scores the product stored.
"""
from __future__ import annotations

SEMANTIC_WEIGHT = 0.70
SKILL_WEIGHT = 0.30
FORMULA = "0.70 * semantic + 0.30 * skill"


def calculate_hybrid_score(semantic_score: float, skill_score: float) -> float:
    """Combine cosine similarity and a [0, 1] skill proportion."""

    return SEMANTIC_WEIGHT * float(semantic_score) + SKILL_WEIGHT * float(skill_score)
