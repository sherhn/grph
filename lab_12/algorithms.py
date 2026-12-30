"""
Математическое ядро для лабораторной работы №12 «Алгоритмы построения кривых и поверхностей».

Вариант 12: пункты 1, 2, 4 и обязательный пункт 6 задания.
Реализует:
1. Квадратичную кривую Безье (геометрический алгоритм де Кастельжо):
   - произвольное количество контрольных вершин (составной сплайн);
   - поэтапное выполнение с расчетом промежуточных вершин P_i^(j);
   - выбор параметра разбиения t и количества разбиений k.
2. Кубическую кривую Безье (тот же алгоритм для степени 3).
4. Поверхность Безье: произвольный массив исходных вершин (сетка R x C)
   и выбор параметра разбиения (плотность сетки поверхности 2^k).
6. Результат каждого метода содержит исходный контрольный полигон,
   уточненный контрольный полигон и вершины текущего этапа для отображения.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float

    def lerp(self, other: "Point2D", t: float) -> "Point2D":
        """Линейная интерполяция (1 - t) * self + t * other (параметрическая запись отрезка)."""
        return Point2D(
            x=(1.0 - t) * self.x + t * other.x,
            y=(1.0 - t) * self.y + t * other.y,
        )


@dataclass(frozen=True)
class IntermediateVertex:
    """Промежуточная вершина текущего этапа построения с подписью в нотации методички."""
    label: str
    point: Point2D


@dataclass
class CurveBuildResult:
    """Результат построения кривой на текущем шаге разбиения (пункты 1, 2, 6 задания)."""
    original_points: List[Point2D]
    refined_polygon: List[Point2D] = field(default_factory=list)
    construction_segments: List[Tuple[Point2D, Point2D]] = field(default_factory=list)
    intermediate_vertices: List[IntermediateVertex] = field(default_factory=list)
    curve_points: List[Point2D] = field(default_factory=list)


def _de_casteljau_stage(
    ctrl: List[Point2D],
    t: float,
    arc_prefix: str = "",
) -> Tuple[List[Point2D], List[Point2D], List[Tuple[Point2D, Point2D]], List[IntermediateVertex]]:
    """
    Один этап разбиения ломаной де Кастельжо для сегмента произвольной степени.

    Строит пирамиду уровней: levels[0] = контрольные точки сегмента, каждый следующий
    уровень — точки P_i^(lvl), делящие отрезки предыдущего в отношении t (формулы 1-3).

    Возвращает:
    - left_poly:  контрольный полигон левой поддуги (первые точки каждого уровня);
    - right_poly: контрольный полигон правой поддуги (последние точки уровней в обратном порядке);
    - chords:     вспомогательные отрезки построения последнего уровня;
    - intermediates: промежуточные вершины этапа с подписями P_i^(lvl).
    """
    levels: List[List[Point2D]] = [list(ctrl)]
    deg = len(ctrl) - 1

    intermediates: List[IntermediateVertex] = []
    chords: List[Tuple[Point2D, Point2D]] = []

    for lvl in range(1, deg + 1):
        prev = levels[lvl - 1]
        cur: List[Point2D] = []
        for j in range(len(prev) - 1):
            pt = prev[j].lerp(prev[j + 1], t)
            cur.append(pt)
            if arc_prefix:
                intermediates.append(IntermediateVertex(label=f"{arc_prefix}:P{j + 1}^({lvl})", point=pt))
            else:
                intermediates.append(IntermediateVertex(label=f"P{j + 1}^({lvl})", point=pt))
        levels.append(cur)
        for j in range(len(cur) - 1):
            chords.append((cur[j], cur[j + 1]))

    left_poly = [levels[lvl][0] for lvl in range(deg + 1)]
    right_poly = [levels[lvl][-1] for lvl in range(deg, -1, -1)]
    return left_poly, right_poly, chords, intermediates


def _build_piecewise_bezier(
    points: List[Point2D],
    degree: int,
    subdivisions: int,
    t: float,
) -> CurveBuildResult:
    """
    Строит кривую Безье заданной степени (2 или 3) с поэтапным уточнением.

    При количестве вершин, большем (degree + 1), последовательность разбивается
    на сегменты с общими стыковыми вершинами (составной сплайн Безье).
    За `subdivisions` этапов каждый сегмент делится на 2^subdivisions поддуг.
    """
    orig = list(points)
    t = max(0.01, min(0.99, float(t)))
    subdivisions = max(0, int(subdivisions))

    if len(orig) < 2 or subdivisions == 0:
        return CurveBuildResult(original_points=orig, refined_polygon=list(orig))

    # Разбиение последовательности вершин на сегменты по `degree` шагов:
    # для степени 2: [P0,P1,P2], [P2,P3,P4], ...; для степени 3: [P0..P3], [P3..P6], ...
    segments: List[List[Point2D]] = []
    idx = 0
    n = len(orig)
    while idx < n - 1:
        end_idx = min(idx + degree, n - 1)
        segments.append(orig[idx : end_idx + 1])
        idx = end_idx

    arcs: List[List[Point2D]] = [list(seg) for seg in segments]

    all_refined: List[Point2D] = []
    all_chords: List[Tuple[Point2D, Point2D]] = []
    all_intermediates: List[IntermediateVertex] = []
    curve_pts: List[Point2D] = []

    for _ in range(subdivisions):
        next_arcs: List[List[Point2D]] = []
        step_chords: List[Tuple[Point2D, Point2D]] = []
        step_intermediates: List[IntermediateVertex] = []

        # При единственной дуге вершины подписываются по нотации методички (P_i^(lvl)),
        # при нескольких дугах к подписи добавляется номер дуги уточнения.
        multi_arc = len(arcs) > 1
        for arc_idx, arc in enumerate(arcs):
            prefix = f"c{arc_idx + 1}" if multi_arc else ""
            left, right, chords, interm = _de_casteljau_stage(arc, t, arc_prefix=prefix)
            next_arcs.append(left)
            next_arcs.append(right)
            step_chords.extend(chords)
            step_intermediates.extend(interm)

        arcs = next_arcs
        all_chords = step_chords
        all_intermediates = step_intermediates

    # Уточненный контрольный полигон: поддуги стыкуются без дублирования общих вершин
    for arc in arcs:
        if not all_refined:
            all_refined.extend(arc)
        else:
            all_refined.extend(arc[1:])

    # Точки дуги кривой: начало первой поддуги и концы всех поддуг
    curve_pts = [arcs[0][0]]
    for arc in arcs:
        curve_pts.append(arc[-1])

    return CurveBuildResult(
        original_points=orig,
        refined_polygon=all_refined,
        construction_segments=all_chords,
        intermediate_vertices=all_intermediates,
        curve_points=curve_pts,
    )


def build_bezier_quadratic(
    points: List[Point2D],
    subdivisions: int,
    t: float = 0.5,
) -> CurveBuildResult:
    """Пункт 1: квадратичная кривая Безье (и составной квадратичный сплайн при N > 3)."""
    return _build_piecewise_bezier(points, degree=2, subdivisions=subdivisions, t=t)


def build_bezier_cubic(
    points: List[Point2D],
    subdivisions: int,
    t: float = 0.5,
) -> CurveBuildResult:
    """Пункт 2: кубическая кривая Безье (и составной кубический сплайн при N > 4)."""
    return _build_piecewise_bezier(points, degree=3, subdivisions=subdivisions, t=t)


# ---------------------------------------------------------------------------
# Поверхность Безье (пункт 4 задания, вариант 12)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Point3D:
    x: float
    y: float
    z: float


@dataclass
class SurfaceBuildResult:
    """Результат построения поверхности Безье (пункты 4, 6 задания)."""
    control_grid: List[List[Point3D]]
    surface_grid: List[List[Point3D]] = field(default_factory=list)


def bernstein_poly(i: int, n: int, t: float) -> float:
    """Базисный полином Бернштейна b_{i,n}(t) = C(n, i) * t^i * (1 - t)^(n - i)."""
    return math.comb(n, i) * (t ** i) * ((1.0 - t) ** (n - i))


def build_bezier_surface(
    control_grid: List[List[Point3D]],
    subdivisions: int,
) -> SurfaceBuildResult:
    """
    Пункт 4: строит поверхность Безье по массиву контрольных точек {P_{i,j}}
    размера (n + 1) x (m + 1) (выражение 5 методических указаний):

        p(u, v) = sum_{i=0..n} sum_{j=0..m} P_{i,j} * b_{i,n}(u) * b_{j,m}(v),
        u, v из [0, 1].

    Параметр разбиения k задает плотность сетки поверхности: 2^k интервалов
    на каждую ось (не более 32). При k = 0 возвращается только контрольный полигон.
    """
    rows = len(control_grid)
    cols = len(control_grid[0]) if rows > 0 else 0
    subdivisions = max(0, int(subdivisions))

    if rows < 2 or cols < 2 or subdivisions == 0:
        return SurfaceBuildResult(
            control_grid=[list(r) for r in control_grid],
            surface_grid=[],
        )

    steps = min(32, 2 ** subdivisions)
    n = rows - 1
    m = cols - 1

    u_vals = [k / steps for k in range(steps + 1)]
    v_vals = [k / steps for k in range(steps + 1)]

    # Предварительный расчет полиномов Бернштейна по обоим параметрам
    bu = [[bernstein_poly(i, n, u) for i in range(rows)] for u in u_vals]
    bv = [[bernstein_poly(j, m, v) for j in range(cols)] for v in v_vals]

    surface_grid: List[List[Point3D]] = []
    for iu in range(steps + 1):
        row_pts: List[Point3D] = []
        bu_u = bu[iu]
        for iv in range(steps + 1):
            bv_v = bv[iv]
            sx = sy = sz = 0.0
            for i in range(rows):
                bi = bu_u[i]
                grid_row = control_grid[i]
                for j in range(cols):
                    w = bi * bv_v[j]
                    p = grid_row[j]
                    sx += w * p.x
                    sy += w * p.y
                    sz += w * p.z
            row_pts.append(Point3D(sx, sy, sz))
        surface_grid.append(row_pts)

    return SurfaceBuildResult(
        control_grid=[list(r) for r in control_grid],
        surface_grid=surface_grid,
    )


def default_surface_grid(rows: int = 4, cols: int = 4) -> List[List[Point3D]]:
    """Создает наглядную трехмерную сетку контрольных точек заданного размера."""
    rows = max(2, int(rows))
    cols = max(2, int(cols))
    grid: List[List[Point3D]] = []
    span = 260.0
    for i in range(rows):
        u = i / (rows - 1) - 0.5
        row_pts: List[Point3D] = []
        for j in range(cols):
            v = j / (cols - 1) - 0.5
            x = u * span
            z = v * span
            # Гладкий купол с плавным перегибом по краям
            r2 = u * u + v * v
            y = 110.0 * math.cos(r2 * 4.2) - 20.0
            row_pts.append(Point3D(round(x, 1), round(y, 1), round(z, 1)))
        grid.append(row_pts)
    return grid


# ---------------------------------------------------------------------------
# Сохранение 3D объекта в формате OBJ (лабораторная работа №15)
# ---------------------------------------------------------------------------

def _obj_num(value):
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def bezier_surface_to_obj(result):
    """Поверхность Безье и ее контрольный полигон."""
    lines = ["# Поверхность Безье", "o BezierSurface"]
    grid, count = result.surface_grid, 0
    width = len(grid[0]) if grid else 0
    for row in grid:
        for p in row:
            count += 1
            lines.append(f"v {_obj_num(p.x)} {_obj_num(p.y)} {_obj_num(p.z)}")
    for i in range(len(grid) - 1):
        for j in range(width - 1):
            a = i * width + j + 1
            lines.append(f"f {a} {a + 1} {a + width + 1} {a + width}")

    lines.append("o ControlGrid")
    rows = []
    for row in result.control_grid:
        first = count + 1
        for p in row:
            count += 1
            lines.append(f"v {_obj_num(p.x)} {_obj_num(p.y)} {_obj_num(p.z)}")
        rows.append(range(first, count + 1))
    for nums in rows + [list(n) for n in zip(*rows)]:
        if len(nums) > 1:
            lines.append("l " + " ".join(map(str, nums)))
    return "\n".join(lines) + "\n"


def bezier_curve_to_obj(result):
    """Кривая Безье и ее контрольный полигон (в плоскости z = 0)."""
    lines = ["# Кривая Безье"]
    for name, points in (("BezierCurve", result.curve_points), ("ControlPolygon", result.original_points)):
        lines.append(f"o {name}")
        for p in points:
            lines.append(f"v {_obj_num(p.x)} {_obj_num(p.y)} 0")
        if len(points) > 1:
            lines.append("l " + " ".join(str(i) for i in range(1, len(points) + 1)))
    return "\n".join(lines) + "\n"
