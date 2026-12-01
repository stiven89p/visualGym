"""Geometría de las gráficas SVG del reporte del socio."""

from decimal import Decimal

import pytest

from app.web import charts


def test_bar_chart_scales_to_max_or_target() -> None:
    chart = charts.bar_chart([("a", 1), ("b", 3)], target=4, width=200, height=100)
    assert chart.max_value == 4
    tallest = chart.bars[1]
    assert tallest.value == 3
    assert tallest.height == pytest.approx(0.75 * chart.plot_height)
    assert chart.target_y is not None


def test_bar_chart_all_zero_has_no_division_error() -> None:
    chart = charts.bar_chart([(str(i), 0) for i in range(8)], target=None)
    assert chart.max_value == 1
    assert all(bar.height == 0 for bar in chart.bars)
    assert chart.target_y is None


def test_bar_chart_aria_lists_values_and_target() -> None:
    chart = charts.bar_chart([("a", 3), ("b", 2)], target=3)
    assert "3, 2" in chart.aria
    assert "meta 3" in chart.aria


def test_line_chart_breaks_on_gaps() -> None:
    chart = charts.line_chart([("1", Decimal(40)), ("2", None), ("3", Decimal(55))])
    assert chart.path.count("M") == 2
    assert len(chart.points) == 2


def test_line_chart_higher_weight_is_drawn_higher() -> None:
    chart = charts.line_chart([("1", Decimal(40)), ("2", Decimal(55))])
    assert chart.points[1][1] < chart.points[0][1]


def test_line_chart_single_value_is_centered() -> None:
    chart = charts.line_chart([("1", None), ("2", Decimal(30))], height=70)
    assert len(chart.points) == 1
    assert chart.points[0][1] == pytest.approx(35)


def test_line_chart_empty() -> None:
    chart = charts.line_chart([("1", None), ("2", None)])
    assert chart.path == ""
    assert chart.points == []


def test_ring_percent() -> None:
    ring = charts.ring(75)
    assert ring.dash == pytest.approx(0.75 * ring.circumference)
    assert charts.ring(None).percent == 0
    assert charts.ring(130).percent == 100
