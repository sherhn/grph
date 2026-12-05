"""Модульные тесты алгоритмов отсечения и закрашивания многоугольников (лабораторная работа №13)."""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Point2D,
    FillResult,
    bresenham_line,
    clip_polygon_sutherland_hodgman,
    default_polygon,
    default_window,
    polygon_is_convex,
    rasterize_polygon_outline,
    scanline_fill,
    xor_parity_fill,
)


def point_in_polygon(p: Point2D, polygon: List) -> bool:
    """Тест четности (ray casting): принадлежность точки многоугольнику."""
    inside = False
    n = len(polygon)
    j = n - 1
    for i in range(n):
        pi, pj = polygon[i], polygon[j]
        if (pi.y > p.y) != (pj.y > p.y):
            x_cross = (pj.x - pi.x) * (p.y - pi.y) / (pj.y - pi.y) + pi.x
            if p.x < x_cross:
                inside = not inside
        j = i
    return inside


def distance_to_polygon(p: Point2D, polygon: List) -> float:
    """Минимальное расстояние от точки до границы многоугольника."""
    best = float("inf")
    n = len(polygon)
    for i in range(n):
        a = polygon[i]
        b = polygon[(i + 1) % n]
        abx, aby = b.x - a.x, b.y - a.y
        t = ((p.x - a.x) * abx + (p.y - a.y) * aby) / (abx * abx + aby * aby)
        t = max(0.0, min(1.0, t))
        best = min(best, math.hypot(p.x - (a.x + t * abx), p.y - (a.y + t * aby)))
    return best


def pixel_center(pixel) -> Point2D:
    return Point2D(pixel[0] + 0.5, pixel[1] + 0.5)


SQUARE_WINDOW = [Point2D(0, 0), Point2D(10, 0), Point2D(10, 10), Point2D(0, 10)]


class TestConvexity(unittest.TestCase):
    def test_square_convex_both_orientations(self):
        ccw = [Point2D(0, 0), Point2D(4, 0), Point2D(4, 3), Point2D(0, 3)]
        self.assertTrue(polygon_is_convex(ccw))
        self.assertTrue(polygon_is_convex(list(reversed(ccw))))

    def test_concave_arrow_not_convex(self):
        arrow = [Point2D(0, 0), Point2D(10, 0), Point2D(10, 6), Point2D(5, 2), Point2D(0, 6)]
        self.assertFalse(polygon_is_convex(arrow))

    def test_collinear_points_allowed(self):
        # вырожденные коллинейные вершины не делают многоугольник невыпуклым
        pts = [Point2D(0, 0), Point2D(2, 0), Point2D(4, 0), Point2D(4, 4), Point2D(0, 4)]
        self.assertTrue(polygon_is_convex(pts))

    def test_fully_collinear_line_is_not_window(self):
        # строго коллинейная "ломаная" не является выпуклым окном
        line = [Point2D(0, 0), Point2D(2, 0), Point2D(4, 0), Point2D(6, 0)]
        self.assertFalse(polygon_is_convex(line))

    def test_degenerate_inputs(self):
        self.assertFalse(polygon_is_convex([]))
        self.assertFalse(polygon_is_convex([Point2D(0, 0), Point2D(1, 1)]))


class TestSutherlandHodgman(unittest.TestCase):
    def test_polygon_inside_window_unchanged(self):
        tri = [Point2D(2, 3), Point2D(6, 3), Point2D(4, 7)]
        res = clip_polygon_sutherland_hodgman(tri, SQUARE_WINDOW)
        self.assertEqual(len(res), 3)
        for expected, actual in zip(tri, res):
            self.assertAlmostEqual(expected.x, actual.x, places=9)
            self.assertAlmostEqual(expected.y, actual.y, places=9)

    def test_polygon_outside_window_empty(self):
        tri = [Point2D(20, 20), Point2D(30, 20), Point2D(25, 30)]
        res = clip_polygon_sutherland_hodgman(tri, SQUARE_WINDOW)
        self.assertEqual(res, [])

    def test_square_crossing_window_edge(self):
        # квадрат [5..8] x [2..4], окно 6x6 обрезает справа по x = 6
        poly = [Point2D(5, 2), Point2D(8, 2), Point2D(8, 4), Point2D(5, 4)]
        window = [Point2D(0, 0), Point2D(6, 0), Point2D(6, 6), Point2D(0, 6)]
        res = clip_polygon_sutherland_hodgman(poly, window)
        got = {(round(p.x, 6), round(p.y, 6)) for p in res}
        self.assertEqual(got, {(5, 2), (6, 2), (6, 4), (5, 4)})

    def test_result_vertices_inside_window_halfplanes(self):
        poly = default_polygon()
        window = default_window()
        res = clip_polygon_sutherland_hodgman(poly, window)
        self.assertTrue(len(res) >= 3)
        # окно CCW: все вершины результата слева от каждого ребра окна
        win = list(window)
        area = sum(win[i].x * win[(i + 1) % 5].y - win[(i + 1) % 5].x * win[i].y for i in range(5))
        if area < 0:
            win.reverse()
        n = len(win)
        for p in res:
            for i in range(n):
                a, b = win[i], win[(i + 1) % n]
                cross = (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)
                self.assertGreaterEqual(cross, -1e-7)

    def test_clockwise_window_normalized(self):
        poly = [Point2D(2, 2), Point2D(8, 2), Point2D(8, 8), Point2D(2, 8)]
        ccw = SQUARE_WINDOW
        cw = list(reversed(SQUARE_WINDOW))
        res1 = clip_polygon_sutherland_hodgman(poly, ccw)
        res2 = clip_polygon_sutherland_hodgman(poly, cw)
        self.assertEqual(
            {(round(p.x, 6), round(p.y, 6)) for p in res1},
            {(round(p.x, 6), round(p.y, 6)) for p in res2},
        )
        self.assertEqual(len(res1), 4)

    def test_non_convex_window_raises(self):
        concave = [Point2D(0, 0), Point2D(10, 0), Point2D(10, 10), Point2D(5, 4), Point2D(0, 10)]
        with self.assertRaises(ValueError):
            clip_polygon_sutherland_hodgman([Point2D(0, 0)], concave)

    def test_degenerate_polygon_returns_empty(self):
        self.assertEqual(clip_polygon_sutherland_hodgman([], SQUARE_WINDOW), [])
        line = [Point2D(1, 1), Point2D(2, 2)]
        self.assertEqual(clip_polygon_sutherland_hodgman(line, SQUARE_WINDOW), [])


class TestBresenham(unittest.TestCase):
    def test_horizontal_line(self):
        self.assertEqual(bresenham_line(0, 0, 5, 0), [(i, 0) for i in range(6)])

    def test_vertical_line_reversed_direction(self):
        self.assertEqual(bresenham_line(3, 4, 3, 1), [(3, y) for y in range(4, 0, -1)])

    def test_diagonal_45(self):
        self.assertEqual(bresenham_line(0, 0, 4, 4), [(i, i) for i in range(5)])

    def test_steep_line_endpoints_and_steps(self):
        px = bresenham_line(2, 3, 5, 9)
        self.assertEqual(px[0], (2, 3))
        self.assertEqual(px[-1], (5, 9))
        for (xa, ya), (xb, yb) in zip(px, px[1:]):
            self.assertLessEqual(abs(xb - xa), 1)
            self.assertLessEqual(abs(yb - ya), 1)

    def test_single_point(self):
        self.assertEqual(bresenham_line(7, 7, 7, 7), [(7, 7)])

    def test_outline_is_closed(self):
        poly = [Point2D(0, 0), Point2D(6, 2), Point2D(4, 7), Point2D(-2, 5)]
        px = rasterize_polygon_outline(poly)
        pset = set(px)
        for v in poly:
            self.assertIn((int(round(v.x)), int(round(v.y))), pset)


class TestScanlineFill(unittest.TestCase):
    def test_rectangle_exact_pixel_count(self):
        w, h = 12, 7
        rect = [Point2D(0, 0), Point2D(w, 0), Point2D(w, h), Point2D(0, h)]
        res = scanline_fill(rect)
        self.assertEqual(len(res.pixels), w * h)
        self.assertEqual(set(res.pixels), {(x, y) for x in range(w) for y in range(h)})

    def test_spans_cover_pixels(self):
        rect = [Point2D(0, 0), Point2D(5, 0), Point2D(5, 4), Point2D(0, 4)]
        res = scanline_fill(rect)
        total = sum(x_end - x_start + 1 for _, x_start, x_end in res.spans)
        self.assertEqual(total, len(res.pixels))
        self.assertEqual(res.method, "Построчное сканирование")

    def test_triangle_center_convention_count(self):
        tri = [Point2D(0, 0), Point2D(8, 0), Point2D(0, 8)]
        res = scanline_fill(tri)
        # центр-конвенция: пиксель (i, y) заливается, если (i+0.5) + (y+0.5) <= 8,
        # в строке y ровно (7 - y) пикселей; всего 7+6+...+1 = 28
        self.assertEqual(len(res.pixels), 28)
        for pixel in res.pixels:
            self.assertTrue(point_in_polygon(pixel_center(pixel), tri))

    def test_all_pixels_inside_or_near_boundary(self):
        poly = default_polygon()
        res = scanline_fill(poly)
        for pixel in res.pixels:
            c = pixel_center(pixel)
            if not point_in_polygon(c, poly):
                self.assertLessEqual(distance_to_polygon(c, poly), 0.75)

    def test_concave_polygon_parity_no_bridges(self):
        # невыпуклый «полумесяц»: центральная выемка не должна заливаться
        poly = [
            Point2D(0, 0), Point2D(10, 0), Point2D(10, 8),
            Point2D(7, 3), Point2D(4, 8), Point2D(1, 3), Point2D(0, 8),
        ]
        res = scanline_fill(poly)
        notch = Point2D(4.5 + 0.5, 6.5)  # центр выемки
        # точка выемки снаружи: пиксели в ней не должны появляться
        self.assertFalse(point_in_polygon(notch, poly))
        for pixel in res.pixels:
            c = pixel_center(pixel)
            self.assertFalse(
                point_in_polygon(c, poly) is False and distance_to_polygon(c, poly) > 0.75,
                f"пиксель {pixel} вне многоугольника",
            )

    def test_degenerate_inputs(self):
        self.assertEqual(scanline_fill([]).pixels, [])
        self.assertEqual(scanline_fill([Point2D(1, 1), Point2D(2, 2)]).pixels, [])
        # горизонтальный «полигон» нулевой высоты не заливается
        flat = [Point2D(0, 5), Point2D(6, 5), Point2D(3, 5)]
        self.assertEqual(scanline_fill(flat).pixels, [])


class TestXorParityFill(unittest.TestCase):
    def test_rectangle_matches_scanline_exactly(self):
        w, h = 12, 7
        rect = [Point2D(0, 0), Point2D(w, 0), Point2D(w, h), Point2D(0, h)]
        a = scanline_fill(rect)
        b = xor_parity_fill(rect)
        self.assertEqual(set(a.pixels), set(b.pixels))
        self.assertEqual(len(b.pixels), w * h)
        self.assertEqual(b.method, "XOR по четности")

    def test_triangle_matches_scanline_exactly(self):
        tri = [Point2D(0, 0), Point2D(8, 0), Point2D(0, 8)]
        a = set(scanline_fill(tri).pixels)
        b = set(xor_parity_fill(tri).pixels)
        self.assertEqual(a, b)

    def test_concave_polygon_matches_scanline_exactly(self):
        poly = [
            Point2D(-3, -2), Point2D(6, -4), Point2D(9, 2),
            Point2D(3, 5), Point2D(-1, 7), Point2D(-4, 3),
        ]
        a = set(scanline_fill(poly).pixels)
        b = set(xor_parity_fill(poly).pixels)
        self.assertEqual(a, b)

    def test_default_scene_polygon_matches_scanline(self):
        poly = default_polygon()
        a = set(scanline_fill(poly).pixels)
        b = set(xor_parity_fill(poly).pixels)
        self.assertEqual(a, b)

    def test_degenerate_inputs(self):
        self.assertEqual(xor_parity_fill([]).pixels, [])
        self.assertEqual(xor_parity_fill([Point2D(1, 1), Point2D(2, 2)]).pixels, [])


class TestClippedThenFilled(unittest.TestCase):
    def test_fill_of_clipped_result_consistent(self):
        poly = default_polygon()
        window = default_window()
        clipped = clip_polygon_sutherland_hodgman(poly, window)
        self.assertGreaterEqual(len(clipped), 3)

        res = scanline_fill(clipped)
        self.assertTrue(res.pixels)
        for pixel in res.pixels:
            c = pixel_center(pixel)
            if not point_in_polygon(c, clipped):
                self.assertLessEqual(distance_to_polygon(c, clipped), 0.75)


if __name__ == "__main__":
    unittest.main()
