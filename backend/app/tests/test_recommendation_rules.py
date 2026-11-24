"""Focused tests for transparent rule scoring edge cases."""

from app.services.recommendation.rules import preference_points


def test_practical_preference_matches_compound_category():
    points, reason = preference_points("practical", "Professional / Design")
    assert points == 10.0
    assert "hands-on learning preference" in reason


def test_theoretical_preference_does_not_match_compound_practical_category():
    points, reason = preference_points("theoretical", "Professional / Agriculture")
    assert points == 4.0
    assert "may differ" in reason


def test_compound_academic_category_remains_theoretical():
    points, _ = preference_points("theoretical", "Professional / Healthcare")
    assert points == 10.0
