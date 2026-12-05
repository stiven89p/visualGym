"""Geometría de las gráficas SVG del panel.

Funciones puras: reciben los datos y devuelven coordenadas listas para pintar en la plantilla.
El eje Y del SVG crece hacia abajo, así que un valor mayor tiene una `y` menor.
"""

import math
from dataclasses import dataclass
from decimal import Decimal

BAR_TOP = 14  # espacio para el número sobre la barra
BAR_BOTTOM = 22  # espacio para la etiqueta de la semana
BAR_GAP = 0.3  # fracción del hueco entre barras
LINE_PAD = 8


@dataclass
class Bar:
    x: float
    y: float
    width: float
    height: float
    value: int
    label: str


@dataclass
class BarChart:
    bars: list[Bar]
    target_y: float | None
    width: int
    height: int
    plot_height: float
    baseline: float
    max_value: int
    aria: str


def bar_chart(
    values: list[tuple[str, int]], target: int | None, *, width: int = 720, height: int = 220
) -> BarChart:
    """Barras de `values` (etiqueta, valor) con una línea opcional en `target`."""
    max_value = max([v for _, v in values] + [target or 0, 1])
    plot = height - BAR_TOP - BAR_BOTTOM
    baseline = height - BAR_BOTTOM
    slot = width / max(len(values), 1)
    bar_width = slot * (1 - BAR_GAP)
    bars = []
    for i, (label, value) in enumerate(values):
        h = plot * value / max_value
        bars.append(
            Bar(i * slot + (slot - bar_width) / 2, baseline - h, bar_width, h, value, label)
        )
    target_y = baseline - plot * target / max_value if target else None
    numbers = ", ".join(str(v) for _, v in values)
    aria = f"Asistencia: {numbers} días por semana"
    if target:
        aria += f"; meta {target}"
    return BarChart(bars, target_y, width, height, plot, baseline, max_value, aria)


@dataclass
class LineChart:
    path: str
    points: list[tuple[float, float, str]]  # (x, y, texto del punto)
    width: int
    height: int
    aria: str


def _kg(value: Decimal) -> str:
    return f"{value.normalize():f}".replace(".", ",")


def line_chart(
    values: list[tuple[str, Decimal | None]], *, width: int = 260, height: int = 80
) -> LineChart:
    """Línea del mejor peso por semana. Las semanas sin dato cortan la línea."""
    known = [v for _, v in values if v is not None]
    if not known:
        return LineChart("", [], width, height, "Sin datos")
    low, high = min(known), max(known)
    step = (width - 2 * LINE_PAD) / max(len(values) - 1, 1)
    span = height - 2 * LINE_PAD
    points: list[tuple[float, float, str]] = []
    parts: list[str] = []
    pen_down = False
    for i, (label, value) in enumerate(values):
        if value is None:
            pen_down = False
            continue
        x = LINE_PAD + i * step
        y = height / 2 if high == low else LINE_PAD + span * float((high - value) / (high - low))
        parts.append(f"{'L' if pen_down else 'M'}{x:.1f},{y:.1f}")
        points.append((x, y, f"{label}: {_kg(value)} kg"))
        pen_down = True
    aria = "Mejor peso por semana: " + ", ".join(
        _kg(v) + " kg" if v is not None else "sin dato" for _, v in values
    )
    return LineChart(" ".join(parts), points, width, height, aria)


@dataclass
class Ring:
    dash: float
    circumference: float
    percent: int
    radius: float


def ring(percent: int | None, *, radius: float = 34) -> Ring:
    """Anillo de porcentaje: `dash` es la parte rellena del trazo."""
    value = max(0, min(100, percent or 0))
    circumference = 2 * math.pi * radius
    return Ring(circumference * value / 100, circumference, value, radius)
