"""
Математическое ядро для лабораторной работы №9 «Алгоритмы отсечения отрезков».

Реализованы:
1. Алгоритм Коэна-Сазерленда (Cohen-Sutherland) с 4-битным кодированием областей.
2. Алгоритм разбиения средней точкой (Midpoint Subdivision / Спрулл-Сазерленд).
3. Алгоритм Лианга-Барски (Liang-Barsky, параметрический).
4. Наборы тестовых пресетов (методичка Рис. 1-2, звезда, сетка, случайные).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import IntFlag
from typing import List, Optional, Tuple


# ---------------------------------------------------------------------------
# Кодирование областей (по методическим указаниям)
# Бит 0 (1) - левее окна (LEFT)
# Бит 1 (2) - выше окна  (TOP)
# Бит 2 (4) - ниже окна  (BOTTOM)
# Бит 3 (8) - правее окна (RIGHT)
# ---------------------------------------------------------------------------

class OutCode(IntFlag):
    INSIDE = 0   # 0000
    LEFT   = 1   # 0001 (бит 0)
    TOP    = 2   # 0010 (бит 1)
    BOTTOM = 4   # 0100 (бит 2)
    RIGHT  = 8   # 1000 (бит 3)


def code_to_binary_str(code: int) -> str:
    """Возвращает 4-битное двоичное представление [Бит3 Бит2 Бит1 Бит0] = [П Н В Л]."""
    b3 = "1" if (code & OutCode.RIGHT) else "0"
    b2 = "1" if (code & OutCode.BOTTOM) else "0"
    b1 = "1" if (code & OutCode.TOP) else "0"
    b0 = "1" if (code & OutCode.LEFT) else "0"
    return f"{b3}{b2}{b1}{b0}"


def code_to_human_str(code: int) -> str:
    """Возвращает текстовое описание положения точки относительно окна."""
    if code == 0:
        return "Внутри окна"
    parts = []
    if code & OutCode.LEFT:
        parts.append("Слева")
    if code & OutCode.RIGHT:
        parts.append("Справа")
    if code & OutCode.TOP:
        parts.append("Сверху")
    if code & OutCode.BOTTOM:
        parts.append("Снизу")
    return "-".join(parts)


# ---------------------------------------------------------------------------
# Геометрические структуры
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def distance_to(self, other: Point) -> float:
        return math.hypot(self.x - other.x, self.y - other.y)

    def midpoint_with(self, other: Point) -> Point:
        return Point((self.x + other.x) / 2.0, (self.y + other.y) / 2.0)

    def as_tuple(self) -> Tuple[float, float]:
        return (self.x, self.y)

    def round(self, ndigits: int = 2) -> Point:
        return Point(round(self.x, ndigits), round(self.y, ndigits))


@dataclass
class Segment:
    p1: Point
    p2: Point
    id: str = ""
    color: str = "#2563EB"

    @property
    def length(self) -> float:
        return self.p1.distance_to(self.p2)

    def clone(self) -> Segment:
        return Segment(Point(self.p1.x, self.p1.y), Point(self.p2.x, self.p2.y), self.id, self.color)


@dataclass
class ClipWindow:
    x_min: float
    y_min: float
    x_max: float
    y_max: float

    def __post_init__(self):
        if self.x_min > self.x_max:
            self.x_min, self.x_max = self.x_max, self.x_min
        if self.y_min > self.y_max:
            self.y_min, self.y_max = self.y_max, self.y_min

    @property
    def width(self) -> float:
        return self.x_max - self.x_min

    @property
    def height(self) -> float:
        return self.y_max - self.y_min

    @property
    def center(self) -> Point:
        return Point((self.x_min + self.x_max) / 2.0, (self.y_min + self.y_max) / 2.0)

    def contains_point(self, p: Point) -> bool:
        return (self.x_min <= p.x <= self.x_max) and (self.y_min <= p.y <= self.y_max)

    def outcode(self, p: Point) -> int:
        """Вычисляет 4-битовый код положения точки относительно окна."""
        code = OutCode.INSIDE
        if p.x < self.x_min:
            code |= OutCode.LEFT
        elif p.x > self.x_max:
            code |= OutCode.RIGHT

        if p.y > self.y_max:
            code |= OutCode.TOP
        elif p.y < self.y_min:
            code |= OutCode.BOTTOM

        return int(code)


@dataclass
class ClipResult:
    visible: bool
    clipped_segment: Optional[Segment]
    original_segment: Segment
    algorithm: str
    status: str  # "полностью_виден", "полностью_отброшен", "частично_отсечен"


# ---------------------------------------------------------------------------
# 1. Алгоритм Коэна-Сазерленда
# ---------------------------------------------------------------------------

def clip_cohen_sutherland(segment: Segment, window: ClipWindow) -> ClipResult:
    """Алгоритм отсечения отрезка прямоугольным окном Сазерленда-Коэна."""
    p1 = Point(segment.p1.x, segment.p1.y)
    p2 = Point(segment.p2.x, segment.p2.y)
    code1 = window.outcode(p1)
    code2 = window.outcode(p2)

    iterations = 0
    visible = False
    clipped_seg: Optional[Segment] = None
    status = "полностью_отброшен"

    while True:
        iterations += 1

        # Случай 1: Полная видимость (оба кода 0000)
        if (code1 | code2) == 0:
            visible = True
            status = "полностью_виден" if iterations == 1 else "частично_отсечен"
            clipped_seg = Segment(p1, p2, segment.id, segment.color)
            break

        # Случай 2: Тривиальная невидимость (code1 & code2 != 0)
        if (code1 & code2) != 0:
            visible = False
            status = "полностью_отброшен"
            clipped_seg = None
            break

        # Случай 3: Пересечение хотя бы с одной границей
        code_out = code1 if code1 != 0 else code2

        x, y = 0.0, 0.0
        dx = p2.x - p1.x
        dy = p2.y - p1.y

        if code_out & OutCode.LEFT:
            x = window.x_min
            y = p1.y + dy * (window.x_min - p1.x) / dx if dx != 0 else p1.y
        elif code_out & OutCode.RIGHT:
            x = window.x_max
            y = p1.y + dy * (window.x_max - p1.x) / dx if dx != 0 else p1.y
        elif code_out & OutCode.TOP:
            y = window.y_max
            x = p1.x + dx * (window.y_max - p1.y) / dy if dy != 0 else p1.x
        elif code_out & OutCode.BOTTOM:
            y = window.y_min
            x = p1.x + dx * (window.y_min - p1.y) / dy if dy != 0 else p1.x

        intersection = Point(x, y)

        if code_out == code1:
            p1 = intersection
            code1 = window.outcode(p1)
        else:
            p2 = intersection
            code2 = window.outcode(p2)

        if iterations > 10:
            break

    return ClipResult(
        visible=visible,
        clipped_segment=clipped_seg,
        original_segment=segment,
        algorithm="Коэн-Сазерленд",
        status=status
    )


# ---------------------------------------------------------------------------
# 2. Алгоритм разбиения средней точкой (Midpoint Subdivision)
# ---------------------------------------------------------------------------

def clip_midpoint_subdivision(
    segment: Segment,
    window: ClipWindow,
    eps: float = 1e-3
) -> ClipResult:
    """Алгоритм отсечения отрезка методом разбиения средней точкой (Спрулл-Сазерленд)."""
    p1 = Point(segment.p1.x, segment.p1.y)
    p2 = Point(segment.p2.x, segment.p2.y)
    code1 = window.outcode(p1)
    code2 = window.outcode(p2)

    if (code1 & code2) != 0:
        return ClipResult(
            visible=False,
            clipped_segment=None,
            original_segment=segment,
            algorithm="Разбиение средней точкой",
            status="полностью_отброшен"
        )

    if (code1 | code2) == 0:
        return ClipResult(
            visible=True,
            clipped_segment=segment.clone(),
            original_segment=segment,
            algorithm="Разбиение средней точкой",
            status="полностью_виден"
        )

    # Двоичный поиск границы между точкой внутри и точкой снаружи
    def find_boundary(p_in: Point, p_out: Point) -> Point:
        curr_in = p_in
        curr_out = p_out
        while curr_in.distance_to(curr_out) > eps:
            pm = curr_in.midpoint_with(curr_out)
            if window.outcode(pm) == 0:
                curr_in = pm
            else:
                curr_out = pm
        return curr_in

    # Случай А: Один конец внутри, другой снаружи
    if code1 == 0 and code2 != 0:
        new_p2 = find_boundary(p1, p2)
        return ClipResult(
            visible=True,
            clipped_segment=Segment(p1, new_p2, segment.id, segment.color),
            original_segment=segment,
            algorithm="Разбиение средней точкой",
            status="частично_отсечен"
        )

    if code1 != 0 and code2 == 0:
        new_p1 = find_boundary(p2, p1)
        return ClipResult(
            visible=True,
            clipped_segment=Segment(new_p1, p2, segment.id, segment.color),
            original_segment=segment,
            algorithm="Разбиение средней точкой",
            status="частично_отсечен"
        )

    # Случай Б: Оба конца снаружи, но отрезок может пересекать окно
    def find_inside(a: Point, b: Point, depth: int = 0) -> Optional[Point]:
        if (window.outcode(a) & window.outcode(b)) != 0:
            return None

        pm = a.midpoint_with(b)
        if window.outcode(pm) == 0:
            return pm

        if a.distance_to(b) <= eps or depth >= 18:
            return None

        res = find_inside(a, pm, depth + 1)
        if res is not None:
            return res
        return find_inside(pm, b, depth + 1)

    inside_pt = find_inside(p1, p2)
    if inside_pt is None:
        return ClipResult(
            visible=False,
            clipped_segment=None,
            original_segment=segment,
            algorithm="Разбиение средней точкой",
            status="полностью_отброшен"
        )

    b1 = find_boundary(inside_pt, p1)
    b2 = find_boundary(inside_pt, p2)
    return ClipResult(
        visible=True,
        clipped_segment=Segment(b1, b2, segment.id, segment.color),
        original_segment=segment,
        algorithm="Разбиение средней точкой",
        status="частично_отсечен"
    )


# ---------------------------------------------------------------------------
# 3. Алгоритм Лианга-Барски
# ---------------------------------------------------------------------------

def clip_liang_barsky(segment: Segment, window: ClipWindow) -> ClipResult:
    """Параметрический алгоритм отсечения отрезка Лианга-Барски."""
    p1 = Point(segment.p1.x, segment.p1.y)
    p2 = Point(segment.p2.x, segment.p2.y)
    dx = p2.x - p1.x
    dy = p2.y - p1.y

    p = [-dx, dx, -dy, dy]
    q = [
        p1.x - window.x_min,
        window.x_max - p1.x,
        p1.y - window.y_min,
        window.y_max - p1.y
    ]

    t_enter = 0.0
    t_leave = 1.0

    for k in range(4):
        pk = p[k]
        qk = q[k]
        if pk == 0:
            if qk < 0:
                return ClipResult(
                    visible=False,
                    clipped_segment=None,
                    original_segment=segment,
                    algorithm="Лианг-Барски",
                    status="полностью_отброшен"
                )
        else:
            t = qk / pk
            if pk < 0:
                if t > t_enter:
                    t_enter = t
            else:
                if t < t_leave:
                    t_leave = t

        if t_enter > t_leave:
            return ClipResult(
                visible=False,
                clipped_segment=None,
                original_segment=segment,
                algorithm="Лианг-Барски",
                status="полностью_отброшен"
            )

    p_res1 = Point(p1.x + t_enter * dx, p1.y + t_enter * dy)
    p_res2 = Point(p1.x + t_leave * dx, p1.y + t_leave * dy)
    status = "полностью_виден" if (math.isclose(t_enter, 0.0, abs_tol=1e-5) and math.isclose(t_leave, 1.0, abs_tol=1e-5)) else "частично_отсечен"

    return ClipResult(
        visible=True,
        clipped_segment=Segment(p_res1, p_res2, segment.id, segment.color),
        original_segment=segment,
        algorithm="Лианг-Барски",
        status=status
    )


# ---------------------------------------------------------------------------
# Пресеты отрезков
# ---------------------------------------------------------------------------

def preset_textbook(window: Optional[ClipWindow] = None) -> Tuple[ClipWindow, List[Segment]]:
    """Создает сцену из методических указаний (Рисунок 1 и 2, отрезки a..q)."""
    if window is None:
        window = ClipWindow(x_min=-100.0, y_min=-80.0, x_max=100.0, y_max=80.0)

    w = window.width
    h = window.height
    cx = window.center.x
    cy = window.center.y

    segments = [
        Segment(Point(cx - 0.25 * w, cy - 0.2 * h), Point(cx + 0.25 * w, cy + 0.25 * h), id="a", color="#10B981"),
        Segment(Point(cx - 0.4 * w, window.y_min - 0.3 * h), Point(cx + 0.3 * w, window.y_min - 0.3 * h), id="b", color="#EF4444"),
        Segment(Point(window.x_min - 0.35 * w, cy + 0.2 * h), Point(cx + 0.1 * w, window.y_min - 0.35 * h), id="c", color="#3B82F6"),
        Segment(Point(window.x_min - 0.4 * w, cy - 0.2 * h), Point(cx + 0.2 * w, window.y_max + 0.3 * h), id="d", color="#8B5CF6"),
        Segment(Point(cx, window.y_min - 0.4 * h), Point(cx, window.y_max + 0.4 * h), id="e", color="#EC4899"),
        Segment(Point(cx + 0.2 * w, window.y_max + 0.35 * h), Point(window.x_max + 0.35 * w, cy + 0.2 * h), id="f", color="#F59E0B"),
        Segment(Point(window.x_min - 0.4 * w, cy), Point(window.x_max + 0.4 * w, cy), id="g", color="#14B8A6"),
        Segment(Point(window.x_max + 0.25 * w, cy - 0.3 * h), Point(window.x_max + 0.3 * w, cy + 0.4 * h), id="h", color="#64748B"),
        Segment(Point(cx, cy + 0.1 * h), Point(window.x_max + 0.35 * w, cy + 0.3 * h), id="i", color="#F97316"),
        Segment(Point(window.x_min - 0.3 * w, window.y_min - 0.25 * h), Point(cx - 0.1 * w, cy), id="j", color="#06B6D4"),
        Segment(Point(window.x_min - 0.3 * w, cy - 0.2 * h), Point(cx - 0.2 * w, window.y_min - 0.3 * h), id="k", color="#D97706"),
        Segment(Point(cx - 0.1 * w, window.y_max + 0.3 * h), Point(cx + 0.15 * w, cy - 0.1 * h), id="l", color="#4F46E5"),
        Segment(Point(cx + 0.3 * w, cy - 0.25 * h), Point(cx + 0.32 * w, cy - 0.23 * h), id="p", color="#84CC16"),
        Segment(Point(cx, window.y_max + 0.2 * h), Point(cx + 0.05 * w, window.y_max + 0.25 * h), id="q", color="#9333EA"),
    ]
    return window, segments


def preset_star(window: ClipWindow, count: int = 24, radius_factor: float = 1.7) -> List[Segment]:
    """Генерирует круговой радиальный пучок лучей (звезду)."""
    cx = window.center.x
    cy = window.center.y
    r = max(window.width, window.height) * radius_factor * 0.5
    palette = ["#2563EB", "#7C3AED", "#DB2777", "#EA580C", "#059669", "#0284C7"]
    segments: List[Segment] = []

    for i in range(count):
        angle = 2.0 * math.pi * i / count
        px = cx + r * math.cos(angle)
        py = cy + r * math.sin(angle)
        segments.append(Segment(Point(cx, cy), Point(px, py), id=f"star_{i+1}", color=palette[i % len(palette)]))

    return segments


def preset_grid(window: ClipWindow, density: int = 8) -> List[Segment]:
    """Генерирует сетку диагоналей."""
    segments: List[Segment] = []
    x_min = window.x_min - 0.5 * window.width
    x_max = window.x_max + 0.5 * window.width
    y_min = window.y_min - 0.5 * window.height
    y_max = window.y_max + 0.5 * window.height

    step_x = (x_max - x_min) / density
    step_y = (y_max - y_min) / density

    for i in range(density + 1):
        segments.append(Segment(Point(x_min + i * step_x, y_min), Point(x_min, y_min + i * step_y), id=f"d1_{i}", color="#6366F1"))
        segments.append(Segment(Point(x_min + i * step_x, y_max), Point(x_max, y_min + i * step_y), id=f"d2_{i}", color="#0EA5E9"))

    return segments


def preset_random(window: ClipWindow, count: int = 30, seed: Optional[int] = None) -> List[Segment]:
    """Генерирует заданное количество случайных отрезков."""
    if seed is not None:
        random.seed(seed)

    margin_x = window.width * 0.8
    margin_y = window.height * 0.8
    palette = ["#2563EB", "#7C3AED", "#DB2777", "#EA580C", "#059669", "#D97706", "#475569"]
    segments: List[Segment] = []

    for i in range(count):
        p1 = Point(random.uniform(window.x_min - margin_x, window.x_max + margin_x),
                   random.uniform(window.y_min - margin_y, window.y_max + margin_y))
        p2 = Point(random.uniform(window.x_min - margin_x, window.x_max + margin_x),
                   random.uniform(window.y_min - margin_y, window.y_max + margin_y))
        segments.append(Segment(p1, p2, id=f"rnd_{i+1}", color=random.choice(palette)))

    return segments
