"""Модульные тесты лабораторной работы №14 (вариант 12)."""

import math
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    OBJECT_HALF,
    OBJECT_SCALE,
    RASTER_SIZE,
    VARIANT_SURFACE,
    Point2D,
    Point3D,
    axes_corner,
    build_surface_sections,
    floating_horizon,
    project_point,
    project_sections,
    rotate_point,
    section_plane_corners,
)

SIZE = 100


def line(x0: float, y0: float, x1: float, y1: float, n: int = 81) -> list:
    return [
        Point2D(x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * i / (n - 1))
        for i in range(n)
    ]


def polyline_length(lines) -> float:
    total = 0.0
    for pts in lines:
        for a, b in zip(pts, pts[1:]):
            total += math.hypot(b.x - a.x, b.y - a.y)
    return total


def assert_points_equal(test: unittest.TestCase, actual, expected, places: int = 6) -> None:
    test.assertEqual(len(actual), len(expected))
    for p, q in zip(actual, expected):
        test.assertAlmostEqual(p.x, q.x, places=places)
        test.assertAlmostEqual(p.y, q.y, places=places)


def random_curves(count: int, seed: int, spread: float) -> list:
    rng = random.Random(seed)
    curves = []
    for _ in range(count):
        ys = [rng.uniform(10.0, 90.0)]
        for _ in range(80):
            ys.append(min(95.0, max(5.0, ys[-1] + rng.uniform(-spread, spread))))
        curves.append([Point2D(float(10 + i), y) for i, y in enumerate(ys)])
    return curves


class TestVariantSurface(unittest.TestCase):
    def test_formula_values(self):
        f = VARIANT_SURFACE.func
        self.assertAlmostEqual(f(0.0, 0.0), math.exp(-1.5 * math.pi) ** 2, places=18)
        self.assertAlmostEqual(f(0.0, 0.0), math.exp(-3.0 * math.pi), places=18)
        self.assertAlmostEqual(f(1.0, 0.0), math.exp(10.0 - 1.5 * math.pi) ** 2, places=18)
        self.assertAlmostEqual(f(math.pi / 2.0, 1.0), math.exp(7.0 * math.pi) + 10.0, places=6)
        top = f(2.0 * math.pi, 2.0 * math.pi)
        self.assertTrue(math.isfinite(top))
        self.assertAlmostEqual(math.log10(top), 37.0 * math.pi / math.log(10.0), places=6)

    def test_finite_on_domain(self):
        for i in range(21):
            x = VARIANT_SURFACE.x_min + (VARIANT_SURFACE.x_max - VARIANT_SURFACE.x_min) * i / 20.0
            for k in range(21):
                z = VARIANT_SURFACE.z_min + (VARIANT_SURFACE.z_max - VARIANT_SURFACE.z_min) * k / 20.0
                self.assertTrue(math.isfinite(VARIANT_SURFACE.func(x, z)))


class TestSurfaceSections(unittest.TestCase):
    def test_shape_and_normalization(self):
        sections = build_surface_sections(VARIANT_SURFACE, sections=7, samples=41)
        self.assertEqual(len(sections), 7)
        self.assertTrue(all(len(curve) == 41 for curve in sections))

        ys = [p.y for curve in sections for p in curve]
        zs = [curve[0].z for curve in sections]
        for curve in sections:
            self.assertAlmostEqual(curve[0].x, -OBJECT_HALF)
            self.assertAlmostEqual(curve[-1].x, OBJECT_HALF)
            for p in curve:
                self.assertGreaterEqual(p.x, -OBJECT_HALF - 1e-12)
                self.assertLessEqual(p.x, OBJECT_HALF + 1e-12)
                self.assertGreaterEqual(p.y, -OBJECT_HALF - 1e-12)
                self.assertLessEqual(p.y, OBJECT_HALF + 1e-12)
                self.assertAlmostEqual(p.z, curve[0].z)
        self.assertAlmostEqual(min(ys), -OBJECT_HALF)
        self.assertAlmostEqual(max(ys), OBJECT_HALF)
        self.assertAlmostEqual(zs[0], -OBJECT_HALF)
        self.assertAlmostEqual(zs[-1], OBJECT_HALF)
        self.assertEqual(zs, sorted(zs))

    def test_single_section_lies_on_z_min(self):
        sections = build_surface_sections(VARIANT_SURFACE, sections=1, samples=5)
        self.assertEqual(len(sections), 1)
        self.assertAlmostEqual(sections[0][0].z, -OBJECT_HALF)

    def test_invalid_counts_raise(self):
        with self.assertRaises(ValueError):
            build_surface_sections(VARIANT_SURFACE, 0, 10)
        with self.assertRaises(ValueError):
            build_surface_sections(VARIANT_SURFACE, 3, 1)


class TestRotationAndProjection(unittest.TestCase):
    def test_yaw_rotation(self):
        p = rotate_point(Point3D(1.0, 0.0, 0.0), 90.0, 0.0)
        self.assertAlmostEqual(p.x, 0.0, places=12)
        self.assertAlmostEqual(p.y, 0.0, places=12)
        self.assertAlmostEqual(p.z, -1.0, places=12)

    def test_pitch_rotation(self):
        p = rotate_point(Point3D(0.0, 1.0, 0.0), 0.0, 90.0)
        self.assertAlmostEqual(p.x, 0.0, places=12)
        self.assertAlmostEqual(p.y, 0.0, places=12)
        self.assertAlmostEqual(p.z, 1.0, places=12)

    def test_rotation_preserves_length(self):
        p = rotate_point(Point3D(0.3, -0.2, 0.7), 37.0, -51.0)
        self.assertAlmostEqual(math.sqrt(p.x ** 2 + p.y ** 2 + p.z ** 2), math.sqrt(0.62), places=12)

    def test_project_point_moves_origin_to_raster_center(self):
        c = project_point(Point3D(0.0, 0.0, 0.0))
        self.assertAlmostEqual(c.x, RASTER_SIZE / 2.0)
        self.assertAlmostEqual(c.y, RASTER_SIZE / 2.0)
        right = project_point(Point3D(1.0, 0.0, 0.0))
        self.assertAlmostEqual(right.x - c.x, OBJECT_SCALE)
        up = project_point(Point3D(0.0, 1.0, 0.0))
        self.assertAlmostEqual(up.y - c.y, OBJECT_SCALE)

    def test_projection_order_front_to_back(self):
        sections = build_surface_sections(VARIANT_SURFACE, 5, 9)
        _, order = project_sections(sections, 0.0, 0.0)
        self.assertEqual(order, [4, 3, 2, 1, 0])
        _, order_yaw = project_sections(sections, 180.0, 0.0)
        self.assertEqual(order_yaw, [0, 1, 2, 3, 4])
        _, order_pitch = project_sections(sections, 0.0, 180.0)
        self.assertEqual(order_pitch, [0, 1, 2, 3, 4])
        _, order_same = project_sections(sections, -40.0, 25.0)
        self.assertEqual(order_same, [4, 3, 2, 1, 0])

    def test_projection_keeps_points_inside_raster_for_any_rotation(self):
        sections = build_surface_sections(VARIANT_SURFACE, 4, 7)
        for yaw in range(-180, 181, 30):
            for pitch in range(-180, 181, 30):
                curves, _ = project_sections(sections, float(yaw), float(pitch))
                for curve in curves:
                    for p in curve:
                        self.assertGreater(p.x, 0.0)
                        self.assertLess(p.x, RASTER_SIZE)
                        self.assertGreater(p.y, 0.0)
                        self.assertLess(p.y, RASTER_SIZE)

    def test_axes_corner(self):
        self.assertEqual(axes_corner(0.0, 0.0), Point3D(-OBJECT_HALF, -OBJECT_HALF, OBJECT_HALF))
        corner_yaw = axes_corner(180.0, 0.0)
        self.assertEqual(corner_yaw, Point3D(OBJECT_HALF, -OBJECT_HALF, -OBJECT_HALF))
        corner_both = axes_corner(180.0, 180.0)
        self.assertEqual(corner_both, Point3D(OBJECT_HALF, OBJECT_HALF, OBJECT_HALF))

    def test_section_plane_corners(self):
        corners = section_plane_corners(0.25)
        self.assertEqual(len(corners), 4)
        self.assertTrue(all(abs(c.x) == OBJECT_HALF and abs(c.y) == OBJECT_HALF for c in corners))
        self.assertTrue(all(c.z == 0.25 for c in corners))


class TestFloatingHorizonBasics(unittest.TestCase):
    NEAR = line(10, 20, 90, 60)
    HIGH = line(10, 40, 90, 80)

    def test_single_curve_is_fully_visible_and_sets_both_horizons(self):
        res = floating_horizon([self.NEAR], raster_size=SIZE)
        self.assertEqual(len(res.curves), 1)
        self.assertEqual(len(res.curves[0].visible), 1)
        assert_points_equal(self, res.curves[0].visible[0], self.NEAR)
        self.assertEqual(res.curves[0].hidden, [])

        self.assertEqual(len(res.upper), SIZE + 1)
        self.assertEqual(res.upper[:10], [None] * 10)
        self.assertEqual(res.upper[91:], [None] * (SIZE + 1 - 91))
        for col in range(10, 91):
            expected = 20.0 + 0.5 * (col - 10)
            self.assertAlmostEqual(res.upper[col], expected, places=9)
            self.assertAlmostEqual(res.lower[col], expected, places=9)
        self.assertEqual(res.upper_line[0], Point2D(10.0, 20.0))
        self.assertEqual(res.upper_line[-1], Point2D(90.0, 60.0))
        self.assertEqual(res.ribs, [])

    def test_far_curve_above_near_one_is_visible(self):
        res = floating_horizon([self.NEAR, self.HIGH], raster_size=SIZE, side_ribs=False)
        self.assertEqual(len(res.curves[1].visible), 1)
        assert_points_equal(self, res.curves[1].visible[0], self.HIGH)
        self.assertEqual(res.curves[1].hidden, [])
        self.assertAlmostEqual(res.upper[30], 50.0)
        self.assertAlmostEqual(res.lower[30], 30.0)

    def test_far_curve_inside_band_is_hidden(self):
        inside = line(10, 30, 90, 70)
        res = floating_horizon([self.NEAR, self.HIGH, inside], raster_size=SIZE, side_ribs=False)
        self.assertEqual(res.curves[2].visible, [])
        self.assertEqual(len(res.curves[2].hidden), 1)
        assert_points_equal(self, res.curves[2].hidden[0], inside)
        self.assertAlmostEqual(res.upper[30], 50.0)
        self.assertAlmostEqual(res.lower[30], 30.0)

    def test_lower_horizon_shows_undercurve(self):
        below = line(10, 10, 90, 50)
        res = floating_horizon([self.NEAR, below], raster_size=SIZE, side_ribs=False)
        self.assertEqual(len(res.curves[1].visible), 1)
        assert_points_equal(self, res.curves[1].visible[0], below)
        self.assertAlmostEqual(res.lower[30], 20.0)
        self.assertEqual(len(res.lower_line), 81)

    def test_crossing_from_inside_band_to_above(self):
        far = line(10, 50, 90, 70)
        res = floating_horizon([line(10, 60, 90, 60), line(10, 40, 90, 40), far],
                               raster_size=SIZE, side_ribs=False)
        visible, hidden = res.curves[2].visible, res.curves[2].hidden
        self.assertEqual(len(visible), 1)
        self.assertEqual(len(hidden), 1)
        self.assertAlmostEqual(visible[0][0].x, 50.0, places=9)
        self.assertAlmostEqual(visible[0][0].y, 60.0, places=9)
        self.assertEqual(visible[0][-1], far[-1])
        self.assertEqual(hidden[0][0], far[0])
        self.assertAlmostEqual(hidden[0][-1].x, 50.0, places=9)
        self.assertAlmostEqual(hidden[0][-1].y, 60.0, places=9)
        self.assertAlmostEqual(res.upper[30], 60.0)
        self.assertAlmostEqual(res.upper[70], 65.0)

    def test_crossing_from_above_into_band(self):
        far = line(10, 70, 90, 50)
        res = floating_horizon([line(10, 60, 90, 60), line(10, 40, 90, 40), far],
                               raster_size=SIZE, side_ribs=False)
        visible, hidden = res.curves[2].visible, res.curves[2].hidden
        self.assertEqual(len(visible), 1)
        self.assertEqual(visible[0][0], far[0])
        self.assertAlmostEqual(visible[0][-1].x, 50.0, places=9)
        self.assertAlmostEqual(visible[0][-1].y, 60.0, places=9)
        self.assertEqual(len(hidden), 1)
        self.assertEqual(hidden[0][-1], far[-1])
        self.assertAlmostEqual(res.upper[20], 67.5)
        self.assertAlmostEqual(res.upper[70], 60.0)

    def test_curve_passing_through_whole_band(self):
        near = line(10, 60, 90, 60)
        low = line(10, 40, 90, 40)
        through = line(10, 70, 90, 30)
        res = floating_horizon([near, low, through], raster_size=SIZE, side_ribs=False)
        visible, hidden = res.curves[2].visible, res.curves[2].hidden
        self.assertEqual(len(visible), 2)
        self.assertEqual(len(hidden), 1)
        self.assertAlmostEqual(visible[0][-1].x, 30.0, places=9)
        self.assertAlmostEqual(visible[0][-1].y, 60.0, places=9)
        self.assertAlmostEqual(visible[1][0].x, 70.0, places=9)
        self.assertAlmostEqual(visible[1][0].y, 40.0, places=9)
        self.assertAlmostEqual(hidden[0][0].x, 30.0, places=9)
        self.assertAlmostEqual(hidden[0][-1].x, 70.0, places=9)
        self.assertAlmostEqual(res.upper[20], 65.0)
        self.assertAlmostEqual(res.lower[80], 35.0)

    def test_reversed_curve_direction_gives_same_result(self):
        near = line(10, 60, 90, 60)
        low = line(10, 40, 90, 40)
        through = line(10, 70, 90, 30)
        forward = floating_horizon([near, low, through], raster_size=SIZE)
        backward = floating_horizon([list(reversed(c)) for c in (near, low, through)], raster_size=SIZE)
        for a, b in zip(forward.curves, backward.curves):
            self.assertEqual(len(a.visible), len(b.visible))
            assert_points_equal(self, a.visible[0], b.visible[0])
        assert_points_equal(self, forward.upper_line, backward.upper_line)
        assert_points_equal(self, forward.lower_line, backward.lower_line)
        self.assertEqual(len(forward.ribs), len(backward.ribs))

    def test_non_monotonic_curve_raises(self):
        zigzag = [Point2D(10, 10), Point2D(50, 40), Point2D(30, 20), Point2D(90, 30)]
        with self.assertRaises(ValueError):
            floating_horizon([zigzag], raster_size=SIZE)

    def test_empty_and_degenerate_inputs(self):
        res = floating_horizon([], raster_size=SIZE)
        self.assertEqual(res.curves, [])
        self.assertEqual(res.upper_line, [])
        self.assertEqual(res.lower_line, [])

        res = floating_horizon([[Point2D(50.0, 50.0)], []], raster_size=SIZE)
        self.assertEqual(len(res.curves), 2)
        self.assertEqual(res.curves[0].visible, [])
        self.assertEqual(res.curves[1].visible, [])
        self.assertEqual(res.upper_line, [])

        with self.assertRaises(ValueError):
            floating_horizon([], raster_size=0)

    def test_vertical_curve_on_single_abscissa(self):
        near = [Point2D(50.0, 10.0), Point2D(50.0, 60.0)]
        far = [Point2D(50.0, 20.0), Point2D(50.0, 80.0)]
        res = floating_horizon([near, far], raster_size=SIZE, side_ribs=False)
        self.assertEqual(len(res.curves[0].visible), 1)
        self.assertEqual(len(res.curves[1].visible), 1)
        assert_points_equal(self, res.curves[1].visible[0], [Point2D(50.0, 60.0), Point2D(50.0, 80.0)])
        assert_points_equal(self, res.curves[1].hidden[0], [Point2D(50.0, 20.0), Point2D(50.0, 60.0)])

    def test_curve_partly_outside_raster_does_not_crash(self):
        near = line(-40, 10, 30, 40)
        far = line(-30, 15, 30, 45)
        res = floating_horizon([near, far], raster_size=SIZE)
        self.assertEqual(len(res.curves), 2)
        self.assertIsNotNone(res.upper[0])
        self.assertAlmostEqual(res.upper[0], 30.0)
        self.assertTrue(all(v is None for v in res.upper[31:]))


class TestFloatingHorizonSideRibs(unittest.TestCase):
    def test_ribs_connect_ends_and_enter_both_horizons(self):
        near = line(10, 20, 90, 60)
        far = line(30, 40, 70, 70)
        res = floating_horizon([near, far], raster_size=SIZE)
        self.assertEqual(len(res.ribs), 2)
        self.assertEqual(res.ribs[0], (Point2D(10.0, 20.0), Point2D(30.0, 40.0)))
        self.assertEqual(res.ribs[1], (Point2D(90.0, 60.0), Point2D(70.0, 70.0)))
        self.assertAlmostEqual(res.upper[20], 30.0)
        self.assertAlmostEqual(res.lower[20], 25.0)

        without = floating_horizon([near, far], raster_size=SIZE, side_ribs=False)
        self.assertEqual(without.ribs, [])
        self.assertAlmostEqual(without.upper[20], 25.0)

    def test_rib_hides_curve_behind_side_face(self):
        near = line(10, 20, 90, 60)
        far = line(30, 40, 70, 70)
        late = line(15, 24, 30, 34)
        with_ribs = floating_horizon([near, far, late], raster_size=SIZE)
        self.assertEqual(with_ribs.curves[2].visible, [])
        without = floating_horizon([near, far, late], raster_size=SIZE, side_ribs=False)
        self.assertEqual(len(without.curves[2].visible), 1)


class TestFloatingHorizonProperties(unittest.TestCase):
    def test_horizons_are_pointwise_envelope_of_curves(self):
        curves = random_curves(30, seed=14, spread=6.0)
        res = floating_horizon(curves, raster_size=SIZE, side_ribs=False)
        for col in range(10, 91):
            values = [c[col - 10].y for c in curves]
            self.assertAlmostEqual(res.upper[col], max(values), places=9)
            self.assertAlmostEqual(res.lower[col], min(values), places=9)

    def test_visible_plus_hidden_length_equals_curve_length(self):
        curves = random_curves(40, seed=7, spread=8.0)
        res = floating_horizon(curves, raster_size=SIZE, side_ribs=False)
        for curve, vis in zip(curves, res.curves):
            total = sum(math.hypot(b.x - a.x, b.y - a.y) for a, b in zip(curve, curve[1:]))
            self.assertAlmostEqual(
                polyline_length(vis.visible) + polyline_length(vis.hidden), total, places=6
            )

    def test_first_curve_is_never_hidden(self):
        curves = []
        for phase in range(12):
            curves.append([Point2D(float(x), 50.0 + 20.0 * math.sin(x / 9.0 + phase)) for x in range(10, 91)])
        res = floating_horizon(curves, raster_size=SIZE, side_ribs=False)
        self.assertEqual(res.curves[0].hidden, [])
        self.assertGreater(polyline_length(res.curves[0].visible), 0.0)


class TestFullPipeline(unittest.TestCase):
    def test_variant_surface_builds_visible_image(self):
        sections = build_surface_sections(VARIANT_SURFACE, sections=12, samples=121)
        curves, order = project_sections(sections, 30.0, 20.0)
        self.assertEqual(order, list(range(11, -1, -1)))
        res = floating_horizon(curves)
        self.assertEqual(len(res.curves), 12)
        self.assertTrue(all(c.visible for c in res.curves))
        self.assertGreater(len(res.upper_line), 0)
        self.assertGreater(len(res.lower_line), 0)
        self.assertEqual(len(res.ribs), 22)
        self.assertEqual(sum(polyline_length(c.hidden) for c in res.curves), 0.0)

        side_curves, _ = project_sections(sections, -60.0, 15.0)
        side = floating_horizon(side_curves)
        visible_total = sum(polyline_length(c.visible) for c in side.curves)
        hidden_total = sum(polyline_length(c.hidden) for c in side.curves)
        self.assertGreater(hidden_total, 0.1 * (visible_total + hidden_total))

    def test_pipeline_stable_for_any_rotation(self):
        sections = build_surface_sections(VARIANT_SURFACE, sections=6, samples=41)
        for yaw in range(-180, 181, 45):
            for pitch in range(-180, 181, 45):
                curves, _ = project_sections(sections, float(yaw), float(pitch))
                res = floating_horizon(curves)
                self.assertEqual(len(res.curves), 6)
                for vis in res.curves:
                    for pts in vis.visible + vis.hidden:
                        self.assertTrue(all(math.isfinite(p.x) and math.isfinite(p.y) for p in pts))


if __name__ == "__main__":
    unittest.main()
