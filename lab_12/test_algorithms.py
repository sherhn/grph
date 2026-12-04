"""Модульные тесты для алгоритмов построения кривых и поверхностей (лабораторная работа №12, вариант 12)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Point2D,
    Point3D,
    bernstein_poly,
    build_bezier_quadratic,
    build_bezier_cubic,
    build_bezier_surface,
    default_surface_grid,
)


def bernstein_curve_2deg(p0: Point2D, p1: Point2D, p2: Point2D, t: float) -> Point2D:
    """Аналитическая запись квадратичной кривой Безье (выражение 4 методички)."""
    u = 1.0 - t
    return Point2D(
        x=u * u * p0.x + 2.0 * u * t * p1.x + t * t * p2.x,
        y=u * u * p0.y + 2.0 * u * t * p1.y + t * t * p2.y,
    )


def bernstein_curve_3deg(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, t: float) -> Point2D:
    """Аналитическая запись кубической кривой Безье."""
    u = 1.0 - t
    return Point2D(
        x=u**3 * p0.x + 3.0 * u**2 * t * p1.x + 3.0 * u * t**2 * p2.x + t**3 * p3.x,
        y=u**3 * p0.y + 3.0 * u**2 * t * p1.y + 3.0 * u * t**2 * p2.y + t**3 * p3.y,
    )


def point_close(a: Point2D, b: Point2D, places: int = 6):
    return (
        abs(a.x - b.x) < 10 ** (-places)
        and abs(a.y - b.y) < 10 ** (-places)
    )


class TestQuadraticBezier(unittest.TestCase):
    """Пункт 1 задания: квадратичная кривая Безье."""

    def test_stage1_intermediate_vertices_match_textbook(self):
        # Промежуточные вершины первого этапа: P1^(1), P2^(1), P1^(2)
        pts = [Point2D(0, 0), Point2D(100, 200), Point2D(200, 0)]
        t = 0.25
        res = build_bezier_quadratic(pts, subdivisions=1, t=t)

        labels = {v.label: v.point for v in res.intermediate_vertices}
        self.assertIn("P1^(1)", labels)
        self.assertIn("P2^(1)", labels)
        self.assertIn("P1^(2)", labels)

        # P1^(1) = (1 - t)P0 + tP1, P2^(1) = (1 - t)P1 + tP2, P1^(2) = (1 - t)P1^(1) + tP2^(1)
        p1_1 = labels["P1^(1)"]
        self.assertAlmostEqual(p1_1.x, 0.75 * 0 + 0.25 * 100)
        self.assertAlmostEqual(p1_1.y, 0.75 * 0 + 0.25 * 200)
        p2_1 = labels["P2^(1)"]
        self.assertAlmostEqual(p2_1.x, 0.75 * 100 + 0.25 * 200)
        self.assertAlmostEqual(p2_1.y, 0.75 * 200 + 0.25 * 0)
        p1_2 = labels["P1^(2)"]
        self.assertAlmostEqual(p1_2.x, 0.75 * p1_1.x + 0.25 * p2_1.x)
        self.assertAlmostEqual(p1_2.y, 0.75 * p1_1.y + 0.25 * p2_1.y)

    def test_stage1_matches_bernstein_analytic(self):
        pts = [Point2D(0, 0), Point2D(100, 200), Point2D(200, 0)]
        t = 0.25
        res = build_bezier_quadratic(pts, subdivisions=1, t=t)

        labels = {v.label: v.point for v in res.intermediate_vertices}
        expected = bernstein_curve_2deg(pts[0], pts[1], pts[2], t)
        self.assertTrue(point_close(labels["P1^(2)"], expected))

        # Точка дуги кривой совпадает с P1^(2) (свойство де Кастельжо)
        self.assertEqual(len(res.curve_points), 3)
        self.assertTrue(point_close(res.curve_points[1], expected))

    def test_endpoints_on_curve_and_refined_polygon_growth(self):
        pts = [Point2D(-50, -80), Point2D(0, 150), Point2D(120, -60)]
        res = build_bezier_quadratic(pts, subdivisions=2, t=0.5)

        # Свойство 1: первая и последняя вершины контрольного полигона принадлежат кривой
        self.assertTrue(point_close(res.curve_points[0], pts[0]))
        self.assertTrue(point_close(res.curve_points[-1], pts[2]))

        # Уточненный полигон: deg * 2^k + 1 = 2 * 4 + 1 = 9 вершин
        self.assertEqual(len(res.refined_polygon), 9)
        # Дуга кривой: 2^k + 1 = 5 точек
        self.assertEqual(len(res.curve_points), 5)

    def test_arbitrary_vertices_piecewise_spline(self):
        # 5 вершин -> 2 квадратичных сегмента со стыком в P2
        pts = [
            Point2D(-180, -90),
            Point2D(-90, 130),
            Point2D(0, -40),
            Point2D(90, 140),
            Point2D(180, -70),
        ]
        res = build_bezier_quadratic(pts, subdivisions=1, t=0.5)

        # Стыковая вершина P2 лежит на дуге составного сплайна
        on_curve = any(point_close(p, pts[2]) for p in res.curve_points)
        self.assertTrue(on_curve)

        # Концы сплайна совпадают с крайними контрольными вершинами
        self.assertTrue(point_close(res.curve_points[0], pts[0]))
        self.assertTrue(point_close(res.curve_points[-1], pts[4]))

    def test_zero_subdivisions_returns_original(self):
        pts = [Point2D(0, 0), Point2D(50, 50), Point2D(100, 0)]
        res = build_bezier_quadratic(pts, subdivisions=0, t=0.5)
        self.assertEqual(res.original_points, pts)
        self.assertEqual(res.refined_polygon, pts)
        self.assertEqual(res.curve_points, [])
        self.assertEqual(res.intermediate_vertices, [])


class TestCubicBezier(unittest.TestCase):
    """Пункт 2 задания: кубическая кривая Безье."""

    def test_stage1_intermediate_vertices_and_bernstein(self):
        pts = [
            Point2D(-180.0, -90.0),
            Point2D(-110.0, 140.0),
            Point2D(90.0, 130.0),
            Point2D(190.0, -100.0),
        ]
        t = 0.25
        res = build_bezier_cubic(pts, subdivisions=1, t=t)

        labels = {v.label: v.point for v in res.intermediate_vertices}
        # Три уровня пирамиды де Кастельжо для степени 3
        for expected_label in ("P1^(1)", "P2^(1)", "P3^(1)", "P1^(2)", "P2^(2)", "P1^(3)"):
            self.assertIn(expected_label, labels)

        expected = bernstein_curve_3deg(pts[0], pts[1], pts[2], pts[3], t)
        self.assertTrue(point_close(labels["P1^(3)"], expected))
        self.assertTrue(point_close(res.curve_points[1], expected))

        # Уточненный полигон: deg * 2^k + 1 = 3 * 2 + 1 = 7 вершин
        self.assertEqual(len(res.refined_polygon), 7)

    def test_two_subdivisions_growth(self):
        pts = [
            Point2D(-100, -60),
            Point2D(-30, 120),
            Point2D(40, 110),
            Point2D(150, -80),
        ]
        res = build_bezier_cubic(pts, subdivisions=2, t=0.5)
        self.assertEqual(len(res.refined_polygon), 3 * 4 + 1)  # 13
        self.assertEqual(len(res.curve_points), 5)  # 2^2 + 1

        # Концы дуги совпадают с P0 и P3
        self.assertTrue(point_close(res.curve_points[0], pts[0]))
        self.assertTrue(point_close(res.curve_points[-1], pts[3]))

    def test_arbitrary_seven_vertices_two_segments(self):
        pts = [
            Point2D(0, 0),
            Point2D(40, 120),
            Point2D(90, 130),
            Point2D(150, 10),
            Point2D(200, 110),
            Point2D(250, -20),
            Point2D(300, 90),
        ]
        res = build_bezier_cubic(pts, subdivisions=1, t=0.5)

        # Стыки сегментов: P0, P3, P6
        self.assertTrue(point_close(res.curve_points[0], pts[0]))
        self.assertTrue(any(point_close(p, pts[3]) for p in res.curve_points))
        self.assertTrue(point_close(res.curve_points[-1], pts[6]))

    def test_multiarc_labels_prefixed(self):
        # На третьем этапе дуг 2^3 = 4: подписи содержат номера дуг уточнения c1..c4
        pts = [
            Point2D(-180, -90),
            Point2D(-110, 140),
            Point2D(90, 130),
            Point2D(190, -100),
        ]
        res = build_bezier_cubic(pts, subdivisions=3, t=0.5)
        labels = [v.label for v in res.intermediate_vertices]
        for arc_no in range(1, 5):
            self.assertTrue(any(lbl.startswith(f"c{arc_no}:") for lbl in labels))


class TestBezierSurface(unittest.TestCase):
    """Пункт 4 задания: поверхность Безье."""

    def test_corners_of_surface_coincide_with_control_points(self):
        # Свойство поверхности Безье: угловые контрольные точки принадлежат поверхности
        grid = default_surface_grid(rows=4, cols=4)
        res = build_bezier_surface(grid, subdivisions=3)
        sg = res.surface_grid

        self.assertTrue(len(sg) > 0)
        self.assertAlmostEqual(sg[0][0].x, grid[0][0].x, places=6)
        self.assertAlmostEqual(sg[0][0].y, grid[0][0].y, places=6)
        self.assertAlmostEqual(sg[0][0].z, grid[0][0].z, places=6)

        self.assertAlmostEqual(sg[-1][-1].x, grid[-1][-1].x, places=6)
        self.assertAlmostEqual(sg[-1][0].x, grid[-1][0].x, places=6)
        self.assertAlmostEqual(sg[0][-1].x, grid[0][-1].x, places=6)

    def test_surface_matches_direct_bernstein_sum(self):
        # Точка p(0.5, 0.5) должна совпадать с прямой суммой по выражению (5)
        grid = default_surface_grid(rows=3, cols=4)
        res = build_bezier_surface(grid, subdivisions=1)
        sg = res.surface_grid

        n = len(grid) - 1
        m = len(grid[0]) - 1
        ex = ey = ez = 0.0
        for i in range(n + 1):
            for j in range(m + 1):
                w = bernstein_poly(i, n, 0.5) * bernstein_poly(j, m, 0.5)
                ex += w * grid[i][j].x
                ey += w * grid[i][j].y
                ez += w * grid[i][j].z

        center = sg[len(sg) // 2][len(sg[0]) // 2]
        self.assertAlmostEqual(center.x, ex, places=6)
        self.assertAlmostEqual(center.y, ey, places=6)
        self.assertAlmostEqual(center.z, ez, places=6)

    def test_arbitrary_grid_size_and_subdivision_density(self):
        # Произвольный массив вершин 3 x 5; плотность сетки = 2^k интервалов на ось
        grid = default_surface_grid(rows=3, cols=5)
        res = build_bezier_surface(grid, subdivisions=2)
        self.assertEqual(len(res.surface_grid), 5)
        self.assertEqual(len(res.surface_grid[0]), 5)

        res_k3 = build_bezier_surface(grid, subdivisions=3)
        self.assertEqual(len(res_k3.surface_grid), 9)
        self.assertEqual(len(res_k3.surface_grid[0]), 9)

    def test_zero_subdivisions_only_control_polygon(self):
        grid = default_surface_grid(rows=4, cols=4)
        res = build_bezier_surface(grid, subdivisions=0)
        self.assertEqual(res.surface_grid, [])
        self.assertEqual(len(res.control_grid), 4)
        self.assertEqual(len(res.control_grid[0]), 4)

    def test_partition_of_unity_on_edges(self):
        # Край поверхности P(u, 0) — кривая Безье: сумма весов равна 1
        grid = default_surface_grid(rows=3, cols=3)
        n = len(grid) - 1
        total = sum(bernstein_poly(i, n, 0.3) for i in range(n + 1))
        self.assertAlmostEqual(total, 1.0, places=9)


class TestDegenerateInputs(unittest.TestCase):
    def test_single_point_curve(self):
        res = build_bezier_quadratic([Point2D(5, 5)], subdivisions=3, t=0.5)
        self.assertEqual(res.refined_polygon, [Point2D(5, 5)])

    def test_degenerate_surface_grid_handled_gracefully(self):
        # Пустая и неполная сетка не приводят к ошибке: поверхность не строится
        res = build_bezier_surface([[]], subdivisions=2)
        self.assertEqual(res.surface_grid, [])

        thin_grid = [[Point3D(0, 0, 0)], [Point3D(10, 20, 30)]]
        res2 = build_bezier_surface(thin_grid, subdivisions=2)
        self.assertEqual(res2.surface_grid, [])


if __name__ == "__main__":
    unittest.main()
