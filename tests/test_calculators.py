"""Pure calculators: plate math, 1RM estimates and percentage table."""

from core.calculators import brzycki_1rm, epley_1rm, percent_table, plate_math


def test_plate_math_exact():
    result = plate_math(100, bar_weight=20)
    assert result["bar_kg"] == 20
    assert result["per_side_kg"] == 40
    assert result["plates"] == [25, 15]
    assert result["loaded_kg"] == 100
    assert result["remainder_kg"] == 0


def test_plate_math_fractional_plates():
    result = plate_math(102.5, bar_weight=20)
    assert result["plates"] == [25, 15, 1.25]
    assert result["loaded_kg"] == 102.5
    assert result["remainder_kg"] == 0


def test_plate_math_remainder_and_validation():
    result = plate_math(61, bar_weight=20)
    assert result["plates"] == [20]
    assert result["loaded_kg"] == 60
    assert result["remainder_kg"] == 1
    empty = plate_math(15, bar_weight=20)
    assert empty["plates"] == []
    assert empty["loaded_kg"] == 20


def test_1rm_formulas_and_table():
    assert round(epley_1rm(100, 5), 1) == 116.7
    assert round(brzycki_1rm(100, 5), 1) == 112.5
    assert round(epley_1rm(100, 1), 1) == 103.3
    assert epley_1rm(None, 5) is None
    table = percent_table(100)
    assert table[0] == {"percent": 100, "weight_kg": 100.0}
    assert any(row["percent"] == 50 for row in table)
    assert all(row["weight_kg"] == round(100 * row["percent"] / 100, 1) for row in table)
