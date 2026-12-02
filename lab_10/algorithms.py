"""
Математическое ядро для лабораторной работы №10 «Алгоритмы построения кривых и поверхностей».

Реализованы алгоритмы построения плоских кривых строго по методическим указаниям:
1. Квадратичная кривая Безье (степень 2, геометрический алгоритм де Кастельжо)
   с поддержкой произвольного числа контрольных вершин (составной сплайн Безье).
2. Кубическая кривая Безье (степень 3, геометрический алгоритм де Кастельжо)
   с поддержкой произвольного числа контрольных вершин (составной сплайн Безье).
3. Кривая Чайкина (итерационное угловое отсечение в пропорциях 1/4 и 3/4).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float

    def lerp(self, other: Point2D, t: float) -> Point2D:
        """Линейная интерполяция (1 - t) * self + t * other."""
        return Point2D(
            x=(1.0 - t) * self.x + t * other.x,
            y=(1.0 - t) * self.y + t * other.y,
        )


@dataclass(frozen=True)
class IntermediateVertex:
    """Именованная промежуточная вершина текущего этапа построения."""
    label: str
    point: Point2D


@dataclass
class CurveBuildResult:
    """Результат построения кривой на выбранном шаге разбиения."""
    original_points: List[Point2D]
    refined_polygon: List[Point2D] = field(default_factory=list)
    construction_segments: List[Tuple[Point2D, Point2D]] = field(default_factory=list)
    intermediate_vertices: List[IntermediateVertex] = field(default_factory=list)
    curve_points: List[Point2D] = field(default_factory=list)


def _subdivide_de_casteljau_segment(
    ctrl: List[Point2D],
    t: float,
    subdivisions: int,
    seg_prefix: str = "",
) -> Tuple[List[Point2D], List[Tuple[Point2D, Point2D]], List[IntermediateVertex], List[Point2D]]:
    """
    Выполняет `subdivisions` этапов геометрического разбиения де Кастельжо
    для одного сегмента Безье произвольной степени (2 или 3, либо вырожденного 1).

    Возвращает:
    - refined_poly: объединенный уточненный контрольный полигон на шаге `subdivisions`;
    - last_chords: вспомогательные отрезки построения на последнем выполненном этапе;
    - last_intermediates: промежуточные вершины, вычисленные на последнем этапе;
    - curve_pts: последовательность точек кривой (граничные и точки деления на дуге).
    """
    n = len(ctrl)
    if n < 2 or subdivisions <= 0:
        return list(ctrl), [], [], []

    # Каждая поддуга хранится как список своих контрольных точек [P0, ..., Pd]
    current_arcs: List[List[Point2D]] = [list(ctrl)]
    last_chords: List[Tuple[Point2D, Point2D]] = []
    last_intermediates: List[IntermediateVertex] = []

    for step_idx in range(1, subdivisions + 1):
        next_arcs: List[List[Point2D]] = []
        step_chords: List[Tuple[Point2D, Point2D]] = []
        step_intermediates: List[IntermediateVertex] = []

        multi_arc = len(current_arcs) > 1

        for arc_idx, arc in enumerate(current_arcs):
            # Уровни пирамиды де Кастельжо: levels[0] = arc
            levels: List[List[Point2D]] = [list(arc)]
            deg = len(arc) - 1

            for lvl in range(1, deg + 1):
                prev_lvl = levels[lvl - 1]
                cur_lvl: List[Point2D] = []
                for j in range(len(prev_lvl) - 1):
                    pt = prev_lvl[j].lerp(prev_lvl[j + 1], t)
                    cur_lvl.append(pt)

                    # Формируем понятную подпись в нотации методички: P_i^(lvl)
                    if not seg_prefix and not multi_arc:
                        lbl = f"P{j + 1}^({lvl})"
                    elif seg_prefix and not multi_arc:
                        lbl = f"{seg_prefix}:P{j + 1}^({lvl})"
                    elif not seg_prefix:
                        lbl = f"c{arc_idx + 1}:P{j + 1}^({lvl})"
                    else:
                        lbl = f"{seg_prefix}.{arc_idx + 1}:P{j + 1}^({lvl})"
                    step_intermediates.append(IntermediateVertex(label=lbl, point=pt))

                levels.append(cur_lvl)
                # Вспомогательные отрезки построения между соседними точками уровня
                for j in range(len(cur_lvl) - 1):
                    step_chords.append((cur_lvl[j], cur_lvl[j + 1]))

            # Левый контрольный полигон: первые точки каждого уровня (от 0 до deg)
            left_arc = [levels[lvl][0] for lvl in range(deg + 1)]
            # Правый контрольный полигон: последние точки каждого уровня (от deg до 0)
            right_arc = [levels[lvl][-1] for lvl in range(deg, -1, -1)]

            next_arcs.append(left_arc)
            next_arcs.append(right_arc)

        current_arcs = next_arcs
        last_chords = step_chords
        last_intermediates = step_intermediates

    # Объединяем уточненные контрольные полигоны всех поддуг без дублирования стыков
    refined_poly: List[Point2D] = []
    for arc in current_arcs:
        if not refined_poly:
            refined_poly.extend(arc)
        else:
            refined_poly.extend(arc[1:])

    # Точки самой дуги кривой: начало первой поддуги и концы всех поддуг
    curve_pts: List[Point2D] = [current_arcs[0][0]]
    for arc in current_arcs:
        curve_pts.append(arc[-1])

    return refined_poly, last_chords, last_intermediates, curve_pts


def _build_piecewise_bezier(
    points: List[Point2D],
    degree: int,
    subdivisions: int,
    t: float,
) -> CurveBuildResult:
    """
    Строит кривую Безье заданной степени (2 или 3) или составной сплайн Безье
    при произвольном количестве контрольных вершин.
    """
    orig = list(points)
    t = max(0.01, min(0.99, float(t)))
    subdivisions = max(0, int(subdivisions))

    if len(orig) < 2:
        return CurveBuildResult(
            original_points=orig,
            refined_polygon=list(orig),
        )

    if subdivisions == 0:
        return CurveBuildResult(
            original_points=orig,
            refined_polygon=list(orig),
        )

    # Разбиваем последовательность вершин на сегменты по `degree` шагов
    # (для квадратичной шаг 2: [0..2], [2..4], ...; для кубической шаг 3: [0..3], [3..6], ...)
    segments_ctrl: List[List[Point2D]] = []
    idx = 0
    n = len(orig)
    while idx < n - 1:
        end_idx = min(idx + degree, n - 1)
        segments_ctrl.append(orig[idx : end_idx + 1])
        idx = end_idx

    all_refined: List[Point2D] = []
    all_chords: List[Tuple[Point2D, Point2D]] = []
    all_intermediates: List[IntermediateVertex] = []
    all_curve: List[Point2D] = []

    multi_seg = len(segments_ctrl) > 1
    for s_idx, seg_ctrl in enumerate(segments_ctrl):
        prefix = f"S{s_idx + 1}" if multi_seg else ""
        ref_poly, chords, interms, curve_pts = _subdivide_de_casteljau_segment(
            seg_ctrl, t=t, subdivisions=subdivisions, seg_prefix=prefix
        )

        if not all_refined:
            all_refined.extend(ref_poly)
        else:
            all_refined.extend(ref_poly[1:])

        all_chords.extend(chords)
        all_intermediates.extend(interms)

        if not all_curve:
            all_curve.extend(curve_pts)
        else:
            all_curve.extend(curve_pts[1:])

    return CurveBuildResult(
        original_points=orig,
        refined_polygon=all_refined,
        construction_segments=all_chords,
        intermediate_vertices=all_intermediates,
        curve_points=all_curve,
    )


def build_bezier_quadratic(
    points: List[Point2D],
    subdivisions: int,
    t: float = 0.5,
) -> CurveBuildResult:
    """Строит квадратичную кривую Безье (и составной квадратичный сплайн при N > 3)."""
    return _build_piecewise_bezier(points, degree=2, subdivisions=subdivisions, t=t)


def build_bezier_cubic(
    points: List[Point2D],
    subdivisions: int,
    t: float = 0.5,
) -> CurveBuildResult:
    """Строит кубическую кривую Безье (и составной кубический сплайн при N > 4)."""
    return _build_piecewise_bezier(points, degree=3, subdivisions=subdivisions, t=t)


def build_chaikin(
    points: List[Point2D],
    subdivisions: int,
) -> CurveBuildResult:
    """
    Строит кривую методом Чайкина для открытой ломаной {P0, P1, ..., Pn}.

    На каждом шаге уточнения каждый отрезок Pi P_{i+1} порождает пару точек:
      Qi = 3/4 * Pi + 1/4 * P_{i+1}
      Ri = 1/4 * Pi + 3/4 * P_{i+1}
    """
    orig = list(points)
    subdivisions = max(0, int(subdivisions))

    if len(orig) < 2 or subdivisions == 0:
        return CurveBuildResult(
            original_points=orig,
            refined_polygon=list(orig),
        )

    current_poly = list(orig)
    last_intermediates: List[IntermediateVertex] = []

    for _ in range(subdivisions):
        next_poly: List[Point2D] = []
        step_intermediates: List[IntermediateVertex] = []

        for i in range(len(current_poly) - 1):
            p_i = current_poly[i]
            p_next = current_poly[i + 1]
            q_i = p_i.lerp(p_next, 0.25)  # 3/4 * Pi + 1/4 * P_{i+1}
            r_i = p_i.lerp(p_next, 0.75)  # 1/4 * Pi + 3/4 * P_{i+1}

            next_poly.append(q_i)
            next_poly.append(r_i)
            step_intermediates.append(IntermediateVertex(label=f"Q{i}", point=q_i))
            step_intermediates.append(IntermediateVertex(label=f"R{i}", point=r_i))

        current_poly = next_poly
        last_intermediates = step_intermediates

    return CurveBuildResult(
        original_points=orig,
        refined_polygon=current_poly,
        construction_segments=[],
        intermediate_vertices=last_intermediates,
        curve_points=current_poly,
    )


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
    """Результат построения поверхности Безье."""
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
    Строит поверхность Безье по массиву контрольных точек {P_{i,j}} размера (n+1) x (m+1):
      p(u, v) = sum_{i=0..n} sum_{j=0..m} P_{i,j} * b_{i,n}(u) * b_{j,m}(v), u, v in [0, 1].
    """
    rows = len(control_grid)
    cols = len(control_grid[0]) if rows > 0 else 0
    subdivisions = max(0, int(subdivisions))

    if rows < 2 or cols < 2 or subdivisions == 0:
        return SurfaceBuildResult(
            control_grid=[list(r) for r in control_grid],
            surface_grid=[],
        )

    # Ограничим плотность сетки до 32 интервалов на ось, чтобы отрисовка оставалась плавной
    steps = min(32, 2 ** subdivisions)
    n = rows - 1
    m = cols - 1

    u_vals = [k / steps for k in range(steps + 1)]
    v_vals = [k / steps for k in range(steps + 1)]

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
            # Выпуклый купол с плавным перегибом по краям
            r2 = u * u + v * v
            y = 110.0 * math.cos(r2 * 4.2) - 20.0
            row_pts.append(Point3D(round(x, 1), round(y, 1), round(z, 1)))
        grid.append(row_pts)
    return grid
