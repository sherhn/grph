"""
Модульные тесты алгоритмов отсечения отрезков (Лабораторная работа №9).
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    Point, Segment, ClipWindow, OutCode,
    clip_cohen_sutherland, clip_midpoint_subdivision, clip_liang_barsky,
    preset_textbook, preset_star, preset_grid, preset_random
)


class TestClippingAlgorithms(unittest.TestCase):
    def setUp(self):
        self.win = ClipWindow(x_min=-50.0, y_min=-50.0, x_max=50.0, y_max=50.0)

    def assertPointsClose(self, p1: Point, p2: Point, tol: float = 1e-2, msg: str = ""):
        self.assertAlmostEqual(p1.x, p2.x, delta=tol, msg=f"{msg} X mismatch: {p1.x} vs {p2.x}")
        self.assertAlmostEqual(p1.y, p2.y, delta=tol, msg=f"{msg} Y mismatch: {p1.y} vs {p2.y}")

    def assertSegmentsClose(self, s1: Segment, s2: Segment, tol: float = 1e-2, msg: str = ""):
        direct = (s1.p1.distance_to(s2.p1) < tol) and (s1.p2.distance_to(s2.p2) < tol)
        reversed_dir = (s1.p1.distance_to(s2.p2) < tol) and (s1.p2.distance_to(s2.p1) < tol)
        self.assertTrue(direct or reversed_dir, f"{msg}: {s1.p1.as_tuple()}->{s1.p2.as_tuple()} vs {s2.p1.as_tuple()}->{s2.p2.as_tuple()}")

    def test_outcodes(self):
        self.assertEqual(self.win.outcode(Point(0, 0)), OutCode.INSIDE)
        self.assertEqual(self.win.outcode(Point(-60, 0)), OutCode.LEFT)
        self.assertEqual(self.win.outcode(Point(60, 0)), OutCode.RIGHT)
        self.assertEqual(self.win.outcode(Point(0, 60)), OutCode.TOP)
        self.assertEqual(self.win.outcode(Point(0, -60)), OutCode.BOTTOM)

        self.assertEqual(self.win.outcode(Point(-60, 60)), OutCode.LEFT | OutCode.TOP)
        self.assertEqual(self.win.outcode(Point(60, 60)), OutCode.RIGHT | OutCode.TOP)
        self.assertEqual(self.win.outcode(Point(-60, -60)), OutCode.LEFT | OutCode.BOTTOM)
        self.assertEqual(self.win.outcode(Point(60, -60)), OutCode.RIGHT | OutCode.BOTTOM)

        self.assertEqual(self.win.outcode(Point(-50, 0)), OutCode.INSIDE)
        self.assertEqual(self.win.outcode(Point(50, 50)), OutCode.INSIDE)

    def test_trivial_accept(self):
        seg = Segment(Point(-20, -10), Point(30, 20), id="inside")

        res_cs = clip_cohen_sutherland(seg, self.win)
        self.assertTrue(res_cs.visible)
        self.assertEqual(res_cs.status, "полностью_виден")
        self.assertSegmentsClose(res_cs.clipped_segment, seg)

        res_ms = clip_midpoint_subdivision(seg, self.win)
        self.assertTrue(res_ms.visible)
        self.assertEqual(res_ms.status, "полностью_виден")
        self.assertSegmentsClose(res_ms.clipped_segment, seg)

        res_lb = clip_liang_barsky(seg, self.win)
        self.assertTrue(res_lb.visible)
        self.assertEqual(res_lb.status, "полностью_виден")
        self.assertSegmentsClose(res_lb.clipped_segment, seg)

    def test_trivial_reject(self):
        seg_left = Segment(Point(-100, -20), Point(-60, 40))
        seg_top = Segment(Point(-30, 80), Point(40, 90))
        seg_corner = Segment(Point(70, 70), Point(100, 90))

        for seg in [seg_left, seg_top, seg_corner]:
            res_cs = clip_cohen_sutherland(seg, self.win)
            self.assertFalse(res_cs.visible)
            self.assertEqual(res_cs.status, "полностью_отброшен")

            res_ms = clip_midpoint_subdivision(seg, self.win)
            self.assertFalse(res_ms.visible)
            self.assertEqual(res_ms.status, "полностью_отброшен")

            res_lb = clip_liang_barsky(seg, self.win)
            self.assertFalse(res_lb.visible)
            self.assertEqual(res_lb.status, "полностью_отброшен")

    def test_single_cut(self):
        seg = Segment(Point(0, 0), Point(100, 0))
        expected = Segment(Point(0, 0), Point(50, 0))

        res_cs = clip_cohen_sutherland(seg, self.win)
        self.assertTrue(res_cs.visible)
        self.assertEqual(res_cs.status, "частично_отсечен")
        self.assertSegmentsClose(res_cs.clipped_segment, expected)

        res_ms = clip_midpoint_subdivision(seg, self.win, eps=1e-3)
        self.assertTrue(res_ms.visible)
        self.assertEqual(res_ms.status, "частично_отсечен")
        self.assertSegmentsClose(res_ms.clipped_segment, expected)

        res_lb = clip_liang_barsky(seg, self.win)
        self.assertTrue(res_lb.visible)
        self.assertEqual(res_lb.status, "частично_отсечен")
        self.assertSegmentsClose(res_lb.clipped_segment, expected)

    def test_double_cut_through(self):
        seg_h = Segment(Point(-100, 10), Point(100, 10))
        exp_h = Segment(Point(-50, 10), Point(50, 10))

        seg_v = Segment(Point(20, -80), Point(20, 80))
        exp_v = Segment(Point(20, -50), Point(20, 50))

        seg_d = Segment(Point(-100, -100), Point(100, 100))
        exp_d = Segment(Point(-50, -50), Point(50, 50))

        for seg, exp in [(seg_h, exp_h), (seg_v, exp_v), (seg_d, exp_d)]:
            res_cs = clip_cohen_sutherland(seg, self.win)
            self.assertTrue(res_cs.visible)
            self.assertSegmentsClose(res_cs.clipped_segment, exp)

            res_ms = clip_midpoint_subdivision(seg, self.win, eps=1e-3)
            self.assertTrue(res_ms.visible)
            self.assertSegmentsClose(res_ms.clipped_segment, exp)

            res_lb = clip_liang_barsky(seg, self.win)
            self.assertTrue(res_lb.visible)
            self.assertSegmentsClose(res_lb.clipped_segment, exp)

    def test_miss_corner(self):
        seg_miss = Segment(Point(-70, 40), Point(-40, 70))

        res_cs = clip_cohen_sutherland(seg_miss, self.win)
        self.assertFalse(res_cs.visible)
        self.assertEqual(res_cs.status, "полностью_отброшен")

        res_ms = clip_midpoint_subdivision(seg_miss, self.win, eps=1e-3)
        self.assertFalse(res_ms.visible)
        self.assertEqual(res_ms.status, "полностью_отброшен")

        res_lb = clip_liang_barsky(seg_miss, self.win)
        self.assertFalse(res_lb.visible)
        self.assertEqual(res_lb.status, "полностью_отброшен")

    def test_edge_cases(self):
        pt_seg = Segment(Point(10, 10), Point(10, 10))
        res_cs = clip_cohen_sutherland(pt_seg, self.win)
        self.assertTrue(res_cs.visible)

        border_seg = Segment(Point(-50, -50), Point(-50, 50))
        res_cs = clip_cohen_sutherland(border_seg, self.win)
        self.assertTrue(res_cs.visible)
        self.assertSegmentsClose(res_cs.clipped_segment, border_seg)

        res_lb = clip_liang_barsky(border_seg, self.win)
        self.assertTrue(res_lb.visible)
        self.assertSegmentsClose(res_lb.clipped_segment, border_seg)

    def test_presets_and_consistency(self):
        win, segs = preset_textbook(self.win)
        self.assertGreater(len(segs), 10)

        for seg in segs:
            res_cs = clip_cohen_sutherland(seg, win)
            res_ms = clip_midpoint_subdivision(seg, win, eps=1e-3)
            res_lb = clip_liang_barsky(seg, win)

            self.assertEqual(res_cs.visible, res_ms.visible, f"CS vs MS visibility mismatch on seg {seg.id}")
            self.assertEqual(res_cs.visible, res_lb.visible, f"CS vs LB visibility mismatch on seg {seg.id}")

            if res_cs.visible:
                self.assertSegmentsClose(res_cs.clipped_segment, res_lb.clipped_segment, tol=1e-2, msg=f"CS vs LB seg {seg.id}")
                self.assertSegmentsClose(res_cs.clipped_segment, res_ms.clipped_segment, tol=0.1, msg=f"CS vs MS seg {seg.id}")

    def test_random_fuzz_consistency(self):
        win = ClipWindow(-75, -50, 75, 50)
        segs = preset_random(win, count=100, seed=12345)
        for i, seg in enumerate(segs):
            res_cs = clip_cohen_sutherland(seg, win)
            res_ms = clip_midpoint_subdivision(seg, win, eps=1e-3)
            res_lb = clip_liang_barsky(seg, win)

            self.assertEqual(res_cs.visible, res_lb.visible, f"Fuzz CS vs LB visibility on seg {i}")
            self.assertEqual(res_cs.visible, res_ms.visible, f"Fuzz CS vs MS visibility on seg {i}")

            if res_cs.visible:
                self.assertSegmentsClose(res_cs.clipped_segment, res_lb.clipped_segment, tol=1e-2, msg=f"Fuzz CS vs LB seg {i}")
                self.assertSegmentsClose(res_cs.clipped_segment, res_ms.clipped_segment, tol=0.1, msg=f"Fuzz CS vs MS seg {i}")


if __name__ == "__main__":
    unittest.main()
