"""Математическое ядро лабораторной работы №14 (вариант 12): поверхность 9в, сечения, поворот, проекция и алгоритм плавающего горизонта."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

_EPS = 1e-9
_TAU = 2.0 * math.pi

RASTER_SIZE = 1000
OBJECT_SCALE = 470.0
OBJECT_HALF = 0.5


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float


@dataclass(frozen=True)
class Point3D:
    x: float
    y: float
    z: float


@dataclass(frozen=True)
class SurfaceFunction:
    key: str
    formula: str
    domain: str
    x_min: float
    x_max: float
    z_min: float
    z_max: float
    func: Callable[[float, float], float]


def _surface_v(x: float, z: float) -> float:
    # exp²(u) понимается как exp(u)²
    e = math.exp(10.0 * x - 1.5 * math.pi)
    return e * e + 10.0 * z ** 3 * math.sin(x) ** 2


VARIANT_SURFACE = SurfaceFunction(
    "в", "y = exp²(10x − 3π/2) + 10z³·sin²(x)",
    "[0, 2π]", 0.0, _TAU, 0.0, _TAU, _surface_v,
)


def build_surface_sections(surface: SurfaceFunction, sections: int, samples: int) -> list[list[Point3D]]:
    """Сечения поверхности плоскостями z = const, нормированные в куб [-0.5, 0.5]^3."""
    if sections < 1:
        raise ValueError("Количество секущих плоскостей должно быть не меньше 1")
    if samples < 2:
        raise ValueError("Количество точек на сечение должно быть не меньше 2")

    xs = [surface.x_min + (surface.x_max - surface.x_min) * i / (samples - 1) for i in range(samples)]
    zs = [surface.z_min + (surface.z_max - surface.z_min) * k / max(1, sections - 1) for k in range(sections)]
    values = [[surface.func(x, z) for x in xs] for z in zs]
    flat = [v for row in values for v in row]
    y_min, y_max = min(flat), max(flat)
    span = y_max - y_min

    norm_x = [(x - surface.x_min) / (surface.x_max - surface.x_min) - OBJECT_HALF for x in xs]
    norm_z = [(z - surface.z_min) / (surface.z_max - surface.z_min) - OBJECT_HALF for z in zs]

    return [
        [Point3D(norm_x[i], (v - y_min) / span - OBJECT_HALF, norm_z[k]) for i, v in enumerate(row)]
        for k, row in enumerate(values)
    ]


def rotate_point(p: Point3D, yaw_deg: float, pitch_deg: float) -> Point3D:
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    x1 = p.x * cy + p.z * sy
    z1 = -p.x * sy + p.z * cy
    return Point3D(x1, p.y * cp - z1 * sp, p.y * sp + z1 * cp)


def project_point(p: Point3D, yaw_deg: float = 0.0, pitch_deg: float = 0.0) -> Point2D:
    r = rotate_point(p, yaw_deg, pitch_deg)
    return Point2D(RASTER_SIZE / 2.0 + r.x * OBJECT_SCALE, RASTER_SIZE / 2.0 + r.y * OBJECT_SCALE)


def project_sections(
    sections: Sequence[Sequence[Point3D]], yaw_deg: float, pitch_deg: float
) -> tuple[list[list[Point2D]], list[int]]:
    nearest_is_last = math.cos(math.radians(pitch_deg)) * math.cos(math.radians(yaw_deg)) >= 0.0
    order = list(range(len(sections) - 1, -1, -1)) if nearest_is_last else list(range(len(sections)))
    curves = [[project_point(p, yaw_deg, pitch_deg) for p in sections[k]] for k in order]
    return curves, order


def section_plane_corners(z: float) -> list[Point3D]:
    h = OBJECT_HALF
    return [Point3D(-h, -h, z), Point3D(h, -h, z), Point3D(h, h, z), Point3D(-h, h, z)]


def axes_corner(yaw_deg: float, pitch_deg: float) -> Point3D:
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    x = -OBJECT_HALF if math.cos(yaw) >= 0.0 else OBJECT_HALF
    z = OBJECT_HALF if math.cos(yaw) * math.cos(pitch) >= 0.0 else -OBJECT_HALF
    y = -OBJECT_HALF if math.cos(pitch) >= 0.0 else OBJECT_HALF
    return Point3D(x, y, z)


@dataclass
class CurveVisibility:
    visible: list[list[Point2D]] = field(default_factory=list)
    hidden: list[list[Point2D]] = field(default_factory=list)


@dataclass
class HorizonResult:
    curves: list[CurveVisibility] = field(default_factory=list)
    upper: list[float | None] = field(default_factory=list)
    lower: list[float | None] = field(default_factory=list)
    upper_line: list[Point2D] = field(default_factory=list)
    lower_line: list[Point2D] = field(default_factory=list)
    ribs: list[tuple[Point2D, Point2D]] = field(default_factory=list)


class _Horizon:
    def __init__(self, size: int, keep_max: bool) -> None:
        self.values: list[float | None] = [None] * (size + 1)
        self.keep_max = keep_max
        self.first = size + 1
        self.last = -1

    @property
    def empty(self) -> bool:
        return self.last < self.first

    def add(self, col: int, y: float) -> None:
        if not 0 <= col < len(self.values):
            return
        old = self.values[col]
        if old is None or (y > old if self.keep_max else y < old):
            self.values[col] = y
        self.first = min(self.first, col)
        self.last = max(self.last, col)

    def value_at(self, x: float) -> float:
        infinity = -math.inf if self.keep_max else math.inf
        if self.empty:
            return infinity
        col = math.floor(x)
        if col < self.first - 1 or col > self.last:
            return infinity
        if col < self.first or col >= self.last:
            return self.extrapolated_at(x)
        lo, hi = self.values[col], self.values[col + 1]
        if lo is None or hi is None:
            return self.extrapolated_at(x)
        return lo + (x - col) * (hi - lo)

    def extrapolated_at(self, x: float) -> float:
        if self.empty:
            return -math.inf if self.keep_max else math.inf
        if x <= self.first:
            lo, hi = self.first, self._neighbor(self.first, 1)
        else:
            lo, hi = self._neighbor(self.last, -1), self.last
        v_lo, v_hi = self.values[lo], self.values[hi]
        if lo == hi or v_lo is None or v_hi is None:
            return v_lo if v_lo is not None else v_hi
        return v_lo + (x - lo) * (v_hi - v_lo)

    def _neighbor(self, col: int, step: int) -> int:
        nxt = col + step
        while self.first <= nxt <= self.last and self.values[nxt] is None:
            nxt += step
        return nxt if self.first <= nxt <= self.last else col

    def polyline(self) -> list[Point2D]:
        return [
            Point2D(float(col), self.values[col])
            for col in range(self.first, self.last + 1)
            if self.values[col] is not None
        ]


class _PolylineBuilder:
    def __init__(self) -> None:
        self.visible: list[list[Point2D]] = []
        self.hidden: list[list[Point2D]] = []
        self._has_last = False
        self._last_visible = False
        self._end = Point2D(math.nan, math.nan)

    def add(self, visible: bool, p: Point2D, q: Point2D) -> None:
        if math.hypot(q.x - p.x, q.y - p.y) <= _EPS:
            return
        lines = self.visible if visible else self.hidden
        if self._has_last and visible == self._last_visible \
                and math.hypot(self._end.x - p.x, self._end.y - p.y) <= _EPS:
            lines[-1].append(q)
        else:
            lines.append([p, q])
        self._has_last = True
        self._last_visible = visible
        self._end = q


def _point_at(a: Point2D, b: Point2D, t: float) -> Point2D:
    return Point2D(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t)


def _left_to_right(points: Sequence[Point2D]) -> list[Point2D]:
    pts = [Point2D(float(p.x), float(p.y)) for p in points]
    if len(pts) >= 2 and pts[-1].x < pts[0].x:
        pts.reverse()
    for a, b in zip(pts, pts[1:]):
        if b.x < a.x - _EPS:
            raise ValueError("Абсциссы секущей кривой должны изменяться монотонно")
    return pts


class _CurveProcessor:
    def __init__(self, upper: _Horizon, lower: _Horizon) -> None:
        self._upper = upper
        self._lower = lower
        self._builder = _PolylineBuilder()

    def run(self, points: Sequence[Point2D]) -> CurveVisibility:
        if len(points) < 2:
            return CurveVisibility()

        exact: list[tuple[int, float]] = []
        spans: list[tuple[int, float, float]] = []
        prev = points[0]
        vis_prev = self._classify(prev)

        size = len(self._upper.values)
        for end in points[1:]:
            start = prev
            dx = end.x - start.x
            first_col = max(-1, math.floor(start.x + _EPS) + 1)
            last_col = min(size, math.ceil(end.x - _EPS) - 1)
            for col in range(first_col, last_col + 1):
                t = (col - start.x) / dx
                sample = Point2D(float(col), start.y + t * (end.y - start.y))
                vis = self._classify(sample)
                self._emit(prev, vis_prev, sample, vis, exact=exact, spans=spans)
                if vis != 0:
                    exact.append((col, sample.y))
                prev, vis_prev = sample, vis

            vis_end = self._classify(end)
            self._emit(prev, vis_prev, end, vis_end, exact=exact, spans=spans)
            prev, vis_prev = end, vis_end

        for col, y in exact:
            self._upper.add(col, y)
            self._lower.add(col, y)
        for col, low, high in spans:
            for c in (col, col + 1):
                self._upper.add(c, high)
                self._lower.add(c, low)
        return CurveVisibility(self._builder.visible, self._builder.hidden)

    def _classify(self, p: Point2D) -> int:
        if p.y > self._upper.value_at(p.x):
            return 1
        if p.y < self._lower.value_at(p.x):
            return -1
        return 0

    def _show(self, p: Point2D, q: Point2D,
              exact: list[tuple[int, float]], spans: list[tuple[int, float, float]]) -> None:
        self._builder.add(True, p, q)
        col_p, col_q = round(p.x), round(q.x)
        p_node = abs(p.x - col_p) <= _EPS
        q_node = abs(q.x - col_q) <= _EPS
        if p_node:
            exact.append((col_p, p.y))
        if q_node:
            exact.append((col_q, q.y))
        if not p_node and not q_node:
            spans.append((math.floor(p.x + _EPS), min(p.y, q.y), max(p.y, q.y)))

    def _emit(self, a: Point2D, va: int, b: Point2D, vb: int,
              exact: list[tuple[int, float]], spans: list[tuple[int, float, float]]) -> None:
        add = self._builder.add
        show = self._show
        if va == 0 and vb == 0:
            add(False, a, b)
        elif va == vb:
            show(a, b, exact, spans)
        elif va == 0 or vb == 0:
            side = vb if va == 0 else va
            t = self._cross(a, b, self._upper if side > 0 else self._lower)
            p = _point_at(a, b, t)
            if va == 0:
                add(False, a, p)
                show(p, b, exact, spans)
            else:
                show(a, p, exact, spans)
                add(False, p, b)
        else:
            first, second = (self._upper, self._lower) if va > 0 else (self._lower, self._upper)
            t1 = self._cross(a, b, first)
            t2 = max(t1, self._cross(a, b, second))
            p1, p2 = _point_at(a, b, t1), _point_at(a, b, t2)
            show(a, p1, exact, spans)
            add(False, p1, p2)
            show(p2, b, exact, spans)

    def _cross(self, a: Point2D, b: Point2D, horizon: _Horizon) -> float:
        ha = horizon.value_at(a.x)
        hb = horizon.value_at(b.x)
        if math.isinf(ha):
            ha = horizon.extrapolated_at(a.x)
        if math.isinf(hb):
            hb = horizon.extrapolated_at(b.x)
        if math.isinf(ha) or math.isinf(hb):
            return 0.0
        den = (b.y - a.y) - (hb - ha)
        if abs(den) <= _EPS:
            return 0.0
        return min(1.0, max(0.0, (ha - a.y) / den))


def _stamp_segment(p: Point2D, q: Point2D, upper: _Horizon, lower: _Horizon) -> None:
    a, b = (p, q) if p.x <= q.x else (q, p)
    dx = b.x - a.x
    if abs(dx) <= _EPS:
        return
    size = len(upper.values)
    first_col = max(-1, math.floor(a.x + _EPS) + 1)
    last_col = min(size, math.ceil(b.x - _EPS) - 1)
    for col in range(first_col, last_col + 1):
        y = a.y + (col - a.x) / dx * (b.y - a.y)
        upper.add(col, y)
        lower.add(col, y)


def floating_horizon(
    curves: Sequence[Sequence[Point2D]], side_ribs: bool = True, raster_size: int = RASTER_SIZE
) -> HorizonResult:
    """Алгоритм плавающего горизонта для кривых, упорядоченных от ближней к наблюдателю к дальней."""
    if raster_size < 1:
        raise ValueError("Размер растра должен быть положительным")

    prepared = [_left_to_right(curve) for curve in curves]
    upper = _Horizon(raster_size, keep_max=True)
    lower = _Horizon(raster_size, keep_max=False)
    result = HorizonResult(upper=upper.values, lower=lower.values)

    starts: list[Point2D] = []
    ends: list[Point2D] = []
    for pts in prepared:
        result.curves.append(_CurveProcessor(upper, lower).run(pts))
        if len(pts) < 2:
            continue
        if side_ribs and starts:
            for rib in ((starts[-1], pts[0]), (ends[-1], pts[-1])):
                _stamp_segment(rib[0], rib[1], upper, lower)
                result.ribs.append(rib)
        starts.append(pts[0])
        ends.append(pts[-1])

    result.upper_line = upper.polyline()
    result.lower_line = lower.polyline()
    return result


# ---------------------------------------------------------------------------
# Сохранение 3D объекта в формате OBJ (лабораторная работа №15)
# ---------------------------------------------------------------------------

def _obj_num(value):
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def surface_to_obj(sections):
    """Поверхность по сечениям: сетка четырехугольных граней."""
    lines = ["# Поверхность", "o Surface"]
    width = len(sections[0]) if sections else 0
    for row in sections:
        for p in row:
            lines.append(f"v {_obj_num(p.x)} {_obj_num(p.y)} {_obj_num(p.z)}")
    for i in range(len(sections) - 1):
        for j in range(width - 1):
            a = i * width + j + 1
            lines.append(f"f {a} {a + width} {a + width + 1} {a + 1}")
    return "\n".join(lines) + "\n"
