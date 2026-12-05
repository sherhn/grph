"""
Математическое ядро для лабораторной работы №13 «Отсечение и закрашивание многоугольников».

По материалам лекции Л-7 (Polygon Clipping & Area Filling):
1. Отсечение многоугольника выпуклым окном — алгоритм Сазерленда-Ходжмана (Sutherland & Hodgman '74):
   последовательное отсечение по полуплоскостям, задаваемым ребрами окна;
2. Вывод результата на растр — алгоритм Брезенхема (построение контура из пикселей);
3. Закрашивание:
   а) построчное сканирование (scan-line): инкрементальные x-пересечения ребер (x += m),
      сортировка на строке и заливка пар отрезков по правилу четности;
   б) XOR-заливка по четности (вариант XOR-1 из лекции): отметка пикселей пересечений ребер
      со скан-линиями, затем накопительный XOR I(x+1,y) = I(x+1,y) XOR I(x,y).

Пиксельная модель: пиксель (i, j) занимает квадрат [i, i+1) x [j, j+1), центр (i+0.5, j+0.5).
Скочная линия j опрашивается в точке yc = j + 0.5. За счет этого прямоугольник с вершинами
(0,0),(W,0),(W,H),(0,H) содержит ровно W*H пикселей в обеих заливках.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Tuple

_EPS = 1e-9


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float


@dataclass
class FillResult:
    """Результат закрашивания многоугольника (пункты 4, 5 задания)."""
    pixels: List[Tuple[int, int]] = field(default_factory=list)
    spans: List[Tuple[int, int, int]] = field(default_factory=list)  # (y, x_start, x_end)
    method: str = ""


# ---------------------------------------------------------------------------
# Геометрические вспомогательные функции
# ---------------------------------------------------------------------------

def _cross(a: Point2D, b: Point2D, p: Point2D) -> float:
    """Векторное произведение (b - a) x (p - a): знак определяет сторону прямой ab."""
    return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)


def polygon_signed_area(points: List[Point2D]) -> float:
    """Знаковая площадь по формуле шнурования (положительная для обхода против часовой)."""
    n = len(points)
    if n < 3:
        return 0.0
    s = 0.0
    for i in range(n):
        p1 = points[i]
        p2 = points[(i + 1) % n]
        s += p1.x * p2.y - p2.x * p1.y
    return s / 2.0


def polygon_is_convex(points: List[Point2D]) -> bool:
    """
    Проверка выпуклости: знаки векторных произведений последовательных ребер
    должны быть единодушны (нулевые повороты-вырождения допускаются).
    """
    n = len(points)
    if n < 3:
        return False
    positive = negative = 0
    for i in range(n):
        a = points[i]
        b = points[(i + 1) % n]
        c = points[(i + 2) % n]
        cross = _cross(a, b, c)
        if cross > _EPS:
            positive += 1
        elif cross < -_EPS:
            negative += 1
    # выпуклый многоугольник содержит хотя бы один ненулевой поворот,
    # и все повороты направлены в одну сторону (вырожденная линия не окно)
    return (positive > 0 and negative == 0) or (negative > 0 and positive == 0)


def _point_in_halfplane(w1: Point2D, w2: Point2D, p: Point2D) -> bool:
    """Внутренность полуплоскости: левая сторона ребра w1->w2 (окно нормализовано к CCW)."""
    return _cross(w1, w2, p) >= -_EPS


def _segment_halfplane_intersection(w1: Point2D, w2: Point2D, p1: Point2D, p2: Point2D) -> Point2D:
    """Точка пересечения отрезка p1p2 с прямой w1w2 (параметрически по p1p2)."""
    f1 = _cross(w1, w2, p1)
    f2 = _cross(w1, w2, p2)
    t = f1 / (f1 - f2)
    return Point2D(p1.x + (p2.x - p1.x) * t, p1.y + (p2.y - p1.y) * t)


def _clip_against_edge(polygon: List[Point2D], w1: Point2D, w2: Point2D) -> List[Point2D]:
    """
    Один этап отсечения по полуплоскости ребра w1w2 (псевдокод из лекции):
      для каждого ребра Pi-1Pi: если оно пересекает границу — выдать точку пересечения;
      если Pi внутри — выдать Pi.
    """
    out: List[Point2D] = []
    n = len(polygon)
    if n == 0:
        return out

    prev = polygon[-1]
    prev_inside = _point_in_halfplane(w1, w2, prev)
    for cur in polygon:
        cur_inside = _point_in_halfplane(w1, w2, cur)
        if cur_inside != prev_inside:
            out.append(_segment_halfplane_intersection(w1, w2, prev, cur))
        if cur_inside:
            out.append(cur)
        prev, prev_inside = cur, cur_inside
    return out


def _dedupe_points(points: List[Point2D]) -> List[Point2D]:
    """Удаляет последовательно дублирующиеся вершины (в кольце, с точностью до eps)."""
    if len(points) < 2:
        return list(points)
    out: List[Point2D] = []
    for p in points:
        if not out or math.hypot(p.x - out[-1].x, p.y - out[-1].y) > _EPS:
            out.append(p)
    if len(out) >= 2 and math.hypot(out[0].x - out[-1].x, out[0].y - out[-1].y) <= _EPS:
        out.pop()
    return out


def clip_polygon_sutherland_hodgman(
    polygon: List[Point2D],
    window: List[Point2D],
) -> List[Point2D]:
    """
    Отсекает многоугольник выпуклым окном (пункты 3-4 задания).

    Окно задается вершинами в произвольной ориентации и нормализуется к обходу
    против часовой стрелки; многоугольник последовательно отсекается каждым
    ребром окна (Sutherland-Hodgman). Возвращает вершины результата (возможно, пустой список).

    raises ValueError: если окно не является выпуклым многоугольником.
    """
    if len(window) < 3 or not polygon_is_convex(window):
        raise ValueError("Отсекающее окно должно быть выпуклым многоугольником (минимум 3 вершины)")
    if len(polygon) < 3:
        return []

    win = list(window)
    if polygon_signed_area(win) < 0:
        win.reverse()

    current = list(polygon)
    for i in range(len(win)):
        if not current:
            return []
        w1 = win[i]
        w2 = win[(i + 1) % len(win)]
        current = _clip_against_edge(current, w1, w2)

    return _dedupe_points(current)


# ---------------------------------------------------------------------------
# Растеризация: алгоритм Брезенхема (вывод результата на растр)
# ---------------------------------------------------------------------------

def bresenham_line(x0: int, y0: int, x1: int, y1: int) -> List[Tuple[int, int]]:
    """Целочисленный алгоритм Брезенхема: все пиксели отрезка, включая концы."""
    pixels: List[Tuple[int, int]] = []
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        pixels.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy
    return pixels


def rasterize_polygon_outline(polygon: List[Point2D]) -> List[Tuple[int, int]]:
    """Контур многоугольника на растре: ребра заменяются отрезками Брезенхема (замкнутый контур)."""
    n = len(polygon)
    if n < 2:
        return []
    vertices = [(int(round(p.x)), int(round(p.y))) for p in polygon]
    pixels: List[Tuple[int, int]] = []
    for i in range(n):
        x0, y0 = vertices[i]
        x1, y1 = vertices[(i + 1) % n]
        pixels.extend(bresenham_line(x0, y0, x1, y1))
    return pixels


# ---------------------------------------------------------------------------
# Закрашивание (пункт 5 задания)
# ---------------------------------------------------------------------------

def _scanline_rows(polygon: List[Point2D]) -> List[Tuple[int, List[float]]]:
    """
    Скан-линии и x-пересечения ребер (построчное сканирование из лекции).

    Для каждого ребра вычисляются пересечения со скан-линиями yc = y + 0.5,
    лежащими внутри вертикального размаха ребра; x инкрементально уточняется
    на шаг m = (x2 - x1) / (y2 - y1). Горизонтальные ребра пропускаются
    (у них нет вертикального размаха).
    """
    rows: dict = {}
    n = len(polygon)
    for i in range(n):
        p1 = polygon[i]
        p2 = polygon[(i + 1) % n]
        if abs(p2.y - p1.y) < _EPS:
            continue  # горизонтальное ребро не пересекает скан-линии
        if p1.y < p2.y:
            xt, yt, xb, yb = p1.x, p1.y, p2.x, p2.y
        else:
            xt, yt, xb, yb = p2.x, p2.y, p1.x, p1.y
        m = (xb - xt) / (yb - yt)
        # строки с центром yc = y + 0.5 в диапазоне [yt, yb)
        y_start = math.ceil(yt - 0.5)
        y_end = math.ceil(yb - 0.5)  # не включается
        x = xt + (y_start + 0.5 - yt) * m
        for y in range(y_start, y_end):
            rows.setdefault(y, []).append(x)
            x += m
    return sorted(rows.items())


def scanline_fill(polygon: List[Point2D]) -> FillResult:
    """
    Построчное сканирование (scan-line fill): x-пересечения сортируются на каждой
    строке и заливаются парами (x1,x2), (x3,x4), ... — правило четности.
    """
    result = FillResult(method="Построчное сканирование")
    if len(polygon) < 3:
        return result

    for y, xs in _scanline_rows(polygon):
        xs.sort()
        if len(xs) % 2 == 1:
            xs.pop()  # защита от вырожденного касания вершины
        for k in range(0, len(xs) - 1, 2):
            x_start = math.ceil(xs[k] - 0.5)
            x_end = math.ceil(xs[k + 1] - 0.5) - 1
            if x_end < x_start:
                continue
            result.spans.append((y, x_start, x_end))
            for x in range(x_start, x_end + 1):
                result.pixels.append((x, y))
    return result


def xor_parity_fill(polygon: List[Point2D]) -> FillResult:
    """
    XOR-заливка по четности (вариант XOR-1 из лекции).

    1) На каждой скан-линии отмечается пиксель пересечения с каждым ребром
       (отметка I(x, y) = 1, повторные отметки в той же точке гасят друг друга —
       четность сохраняется);
    2) Накопительный XOR вдоль строки: I(x+1, y) = I(x+1, y) XOR I(x, y);
    3) Заполненными считаются пиксели с I == 1 (нечетное число отметок левее).
    """
    result = FillResult(method="XOR по четности")
    if len(polygon) < 3:
        return result

    marks: dict = {}
    for y, xs in _scanline_rows(polygon):
        for xf in xs:
            x = math.ceil(xf - 0.5)
            # мультимножество отметок: две отметки в одном пикселе (вершина на
            # скан-линии) гасят друг друга — чётность пересечений сохраняется
            marks.setdefault(y, []).append(x)

    for y in sorted(marks):
        xs = sorted(marks[y])
        x_min, x_max = xs[0], xs[-1]
        flags = [0] * (x_max - x_min + 2)
        for x in xs:
            flags[x - x_min] ^= 1
        # накопительный XOR вдоль строки
        run_start = None
        for k, f in enumerate(flags):
            if k > 0:
                flags[k] ^= flags[k - 1]
            x = x_min + k
            if flags[k] == 1:
                if run_start is None:
                    run_start = x
            elif run_start is not None:
                result.spans.append((y, run_start, x - 1))
                run_start = None
        if run_start is not None:
            result.spans.append((y, run_start, x_max))

    for y, x_start, x_end in result.spans:
        for x in range(x_start, x_end + 1):
            result.pixels.append((x, y))
    return result


def default_polygon() -> List[Point2D]:
    """Невыпуклый шестиугольник по умолчанию (стрелка), частично вне окна."""
    return [
        Point2D(-112.0, -72.0),
        Point2D(-32.0, -112.0),
        Point2D(48.0, -48.0),
        Point2D(120.0, -88.0),
        Point2D(112.0, 32.0),
        Point2D(-48.0, 96.0),
    ]


def default_window() -> List[Point2D]:
    """Выпуклое пятиугольное окно по умолчанию (пункт 3 задания)."""
    return [
        Point2D(-120.0, -32.0),
        Point2D(-56.0, -96.0),
        Point2D(64.0, -80.0),
        Point2D(120.0, 48.0),
        Point2D(-24.0, 104.0),
    ]
