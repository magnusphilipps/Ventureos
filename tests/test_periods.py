"""Tests for period arithmetic (metrics/periods.py)."""

import pytest

from ventureos.metrics.periods import Period, lines_up, month_index, month_label


@pytest.mark.parametrize("text,kind,months,end", [
    ("2026-06", "month", 1, "2026-06"),
    ("2026-Q2", "quarter", 3, "2026-06"),
    ("2026-Q4", "quarter", 3, "2026-12"),
    ("2026", "year", 12, "2026-12"),
    ("FY2026", "fiscal_year", 12, "2026-12"),
])
def test_parse(text, kind, months, end):
    p = Period.parse(text)
    assert (p.kind, p.months, p.end_label) == (kind, months, end)
    assert str(p) == text  # round trip


@pytest.mark.parametrize("bad", ["2026-13", "2026-00", "2026-Q5", "June 2026", "26", "FY26", ""])
def test_parse_rejects_bad_periods(bad):
    with pytest.raises(ValueError):
        Period.parse(bad)


@pytest.mark.parametrize("text,previous", [
    ("2026-06", "2026-05"),
    ("2026-01", "2025-12"),   # crosses a year boundary
    ("2026-Q1", "2025-Q4"),
    ("2026-Q3", "2026-Q2"),
    ("2026", "2025"),
    ("FY2026", "FY2025"),
])
def test_previous(text, previous):
    assert str(Period.parse(text).previous()) == previous


def test_shift_years():
    assert str(Period.parse("2026-06").shift_years(-1)) == "2025-06"
    assert str(Period.parse("2026-Q3").shift_years(-2)) == "2024-Q3"


def test_mixed_formats_sort_by_end_month_then_length():
    texts = ["2026", "2026-Q2", "2026-12", "2026-06", "2026-05", "2025-Q4"]
    ordered = sorted((Period.parse(t) for t in texts), key=Period.sort_key)
    # Plain string sorting would put 2026-Q2 after 2026-12.
    assert [str(p) for p in ordered] == ["2025-Q4", "2026-05", "2026-06", "2026-Q2", "2026-12", "2026"]


def test_month_index_round_trip():
    assert month_label(month_index(2026, 1)) == "2026-01"
    assert month_label(month_index(2026, 12)) == "2026-12"
    assert month_index(2026, 1) - month_index(2025, 12) == 1


def test_two_flows_must_cover_the_same_period():
    q3, sep = Period.parse("2026-Q3"), Period.parse("2026-09")
    assert lines_up(q3, q3, a_is_flow=True, b_is_flow=True)
    assert not lines_up(q3, sep, a_is_flow=True, b_is_flow=True)  # a quarter of revenue ≠ a month of COGS


def test_point_lines_up_with_anything_ending_the_same_month():
    q3, sep, aug = Period.parse("2026-Q3"), Period.parse("2026-09"), Period.parse("2026-08")
    assert lines_up(sep, q3, a_is_flow=False, b_is_flow=True)     # cash at Sep vs burn for Q3
    assert not lines_up(aug, q3, a_is_flow=False, b_is_flow=True)


def test_fiscal_years_only_line_up_with_themselves():
    fy, cal = Period.parse("FY2026"), Period.parse("2026")
    assert lines_up(fy, fy, a_is_flow=True, b_is_flow=False)
    assert not lines_up(fy, cal, a_is_flow=False, b_is_flow=False)
    assert not lines_up(fy, Period.parse("2026-12"), a_is_flow=False, b_is_flow=False)
