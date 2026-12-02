"""Модульные тесты для алгоритмов построения кривых (лабораторная работа №10)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Point2D,
    Point3D,
    build_bezier_quadratic,
    build_bezier_cubic,
    build_chaikin,
    build_bezier_surface,
    default_surface_grid,
)


def bernstein_quadratic(p0: Point2D, p1: Point2D, p2: Point2D, t: float) -> Point2D:
    u = 1.0 - t
    return Point2D(
        x=u * u * p0.x + 2.0 * u * t * p1.x + t * t * p2.x,
        y=u * u * p0.y + 2.0 * u * t * p1.y + t * t * p2.y,
    )


def bernstein_cubic(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, t: float) -> Point2D:
    u = 1.0 - t
    return Point2D(
        x=u**3 * p0.x + 3.0 * u**2 * t * p1.x + 3.0 * u * t**2 * p2.x + t**3 * p3.x,
        y=u**3 * p0.y + 3.0 * u**2 * t * p1.y + 3.0 * u * t**2 * p2.y + t**3 * p3.y,
    )


class TestCurvesAlgorithms(unittest.TestCase):
    def test_quadratic_bezier_step_1_matches_bernstein(self):
        pts = [Point2D(0, 0), Point2D(100, 200), Point2D(200, 0)]
        t = 0.25
        res = build_bezier_quadratic(pts, subdivisions=1, t=t)

        # Промежуточные вершины: P1^(1), P2^(1), P1^(2)
        labels = {v.label: v.point for v in res.intermediate_vertices}
        self.assertIn("P1^(1)", labels)
        self.assertIn("P2^(1)", labels)
        self.assertIn("P1^(2)", labels)

        expected = bernstein_quadratic(pts[0], pts[1], pts[2], t)
        self.assertAlmostEqual(labels["P1^(2)"].x, expected.x, places=6)
        self.assertAlmostEqual(labels["P1^(2)"].y, expected.y, places=6)

        # На 1-м шаге уточненный полигон содержит 5 точек, а дуга кривой — 3 точки
        self.assertEqual(len(res.refined_polygon), 5)
        self.assertEqual(len(res.curve_points), 3)
        self.assertAlmostEqual(res.curve_points[1].x, expected.x, places=6)
        self.assertAlmostEqual(res.curve_points[1].y, expected.y, places=6)

    def test_quadratic_bezier_endpoints_and_arbitrary_vertices(self):
        # 5 точек -> 2 квадратичных сегмента: (P0,P1,P2) и (P2,P3,P4)
        pts = [
            Point2D(-150, 0),
            Point2D(-75, 120),
            Point2D(0, 0),
            Point2D(75, -120),
            Point2D(150, 0),
        ]
        res = build_bezier_quadratic(pts, subdivisions=3, t=0.5)
        self.assertEqual(res.curve_points[0], pts[0])
        self.assertEqual(res.curve_points[-1], pts[-1])
        # Для 2 сегментов и depth=3: каждый дает 2^3 = 8 интервалов -> 17 точек кривой
        self.assertEqual(len(res.curve_points), 17)

    def test_quadratic_bezier_even_vertices_handled(self):
        # 4 точки в квадратичном режиме -> (P0,P1,P2) + линейный хвост (P2,P3)
        pts = [Point2D(0, 0), Point2D(50, 100), Point2D(100, 0), Point2D(150, 50)]
        res = build_bezier_quadratic(pts, subdivisions=2, t=0.5)
        self.assertEqual(res.curve_points[0], pts[0])
        self.assertEqual(res.curve_points[-1], pts[-1])

    def test_cubic_bezier_step_1_matches_bernstein(self):
        pts = [Point2D(0, 0), Point2D(40, 180), Point2D(160, 180), Point2D(200, 0)]
        t = 0.4
        res = build_bezier_cubic(pts, subdivisions=1, t=t)

        labels = {v.label: v.point for v in res.intermediate_vertices}
        self.assertIn("P1^(3)", labels)

        expected = bernstein_cubic(pts[0], pts[1], pts[2], pts[3], t)
        self.assertAlmostEqual(labels["P1^(3)"].x, expected.x, places=6)
        self.assertAlmostEqual(labels["P1^(3)"].y, expected.y, places=6)
        self.assertEqual(len(res.refined_polygon), 7)
        self.assertEqual(len(res.curve_points), 3)

    def test_cubic_bezier_arbitrary_7_vertices(self):
        pts = [Point2D(i * 40, (i % 2) * 100) for i in range(7)]
        res = build_bezier_cubic(pts, subdivisions=2, t=0.5)
        self.assertEqual(res.curve_points[0], pts[0])
        self.assertEqual(res.curve_points[-1], pts[-1])
        self.assertEqual(len(res.curve_points), 9)

    def test_chaikin_step_1_proportions(self):
        # Простой отрезок из 2 точек: P0=(0,0), P1=(100, 80)
        pts = [Point2D(0, 0), Point2D(100, 80)]
        res = build_chaikin(pts, subdivisions=1)

        self.assertEqual(len(res.refined_polygon), 2)
        q0, r0 = res.refined_polygon[0], res.refined_polygon[1]
        self.assertAlmostEqual(q0.x, 25.0, places=6)
        self.assertAlmostEqual(q0.y, 20.0, places=6)
        self.assertAlmostEqual(r0.x, 75.0, places=6)
        self.assertAlmostEqual(r0.y, 60.0, places=6)

    def test_chaikin_textbook_5_vertices(self):
        # Как на рис. 11а-б методички: 5 вершин (4 ребра) -> 8 вершин на 1-м шаге
        pts = [
            Point2D(-160, -80),
            Point2D(-160, 100),
            Point2D(0, 100),
            Point2D(60, -110),
            Point2D(180, 130),
        ]
        res1 = build_chaikin(pts, subdivisions=1)
        self.assertEqual(len(res1.refined_polygon), 8)
        self.assertEqual(len(res1.intermediate_vertices), 8)

        # 2-й шаг: 7 ребер -> 14 вершин
        res2 = build_chaikin(pts, subdivisions=2)
        self.assertEqual(len(res2.refined_polygon), 14)

    def test_zero_subdivisions_and_degenerate_inputs(self):
        pts = [Point2D(10, 20), Point2D(50, 80), Point2D(120, 10)]
        for fn in (build_bezier_quadratic, build_bezier_cubic, build_chaikin):
            res0 = fn(pts, subdivisions=0)
            self.assertEqual(res0.refined_polygon, pts)
            self.assertEqual(res0.curve_points, [])
            self.assertEqual(res0.intermediate_vertices, [])

            res_empty = fn([], subdivisions=3)
            self.assertEqual(res_empty.original_points, [])
            self.assertEqual(res_empty.curve_points, [])

    def test_bezier_surface_corners_and_arbitrary_size(self):
        # Произвольная сетка 3x5
        grid = default_surface_grid(rows=3, cols=5)
        self.assertEqual(len(grid), 3)
        self.assertEqual(len(grid[0]), 5)

        res = build_bezier_surface(grid, subdivisions=2)
        # 2^2 = 4 интервала -> 5x5 узлов
        self.assertEqual(len(res.surface_grid), 5)
        self.assertEqual(len(res.surface_grid[0]), 5)

        # Четыре угловые точки (0,0), (0,m), (n,0), (n,m) должны лежать на поверхности
        for (gi, gj), (si, sj) in [
            ((0, 0), (0, 0)),
            ((0, -1), (0, -1)),
            ((-1, 0), (-1, 0)),
            ((-1, -1), (-1, -1)),
        ]:
            self.assertAlmostEqual(res.surface_grid[si][sj].x, grid[gi][gj].x, places=6)
            self.assertAlmostEqual(res.surface_grid[si][sj].y, grid[gi][gj].y, places=6)
            self.assertAlmostEqual(res.surface_grid[si][sj].z, grid[gi][gj].z, places=6)

    def test_bezier_surface_zero_subdivisions(self):
        grid = default_surface_grid(rows=4, cols=4)
        res = build_bezier_surface(grid, subdivisions=0)
        self.assertEqual(res.surface_grid, [])


if __name__ == "__main__":
    unittest.main()
