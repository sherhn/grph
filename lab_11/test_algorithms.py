"""Модульные тесты для алгоритмов проективных преобразований (лабораторная работа №11)."""

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algorithms import (
    create_hexahedron,
    create_dodecahedron,
    project_polyhedron,
)


def _edge_lengths(verts, edges):
    lengths = []
    for i, j in edges:
        dx = verts[i].x - verts[j].x
        dy = verts[i].y - verts[j].y
        dz = verts[i].z - verts[j].z
        lengths.append(math.sqrt(dx * dx + dy * dy + dz * dz))
    return lengths


def _vertex_degrees(num_verts, edges):
    deg = [0] * num_verts
    for i, j in edges:
        deg[i] += 1
        deg[j] += 1
    return deg


class TestProjectiveAlgorithms(unittest.TestCase):
    def test_hexahedron_topology_and_regularity(self):
        cube = create_hexahedron(radius=100.0)
        self.assertEqual(len(cube.vertices), 8)
        self.assertEqual(len(cube.edges), 12)
        self.assertTrue(all(d == 3 for d in _vertex_degrees(8, cube.edges)))
        lengths = _edge_lengths(cube.vertices, cube.edges)
        for length in lengths:
            self.assertAlmostEqual(length, lengths[0], places=6)

    def test_dodecahedron_topology_and_regularity(self):
        dodec = create_dodecahedron(radius=100.0)
        self.assertEqual(len(dodec.vertices), 20)
        self.assertEqual(len(dodec.edges), 30)
        self.assertTrue(all(d == 3 for d in _vertex_degrees(20, dodec.edges)))
        lengths = _edge_lengths(dodec.vertices, dodec.edges)
        for length in lengths:
            self.assertAlmostEqual(length, lengths[0], places=6)

    def test_orthographic_projection_no_rotation(self):
        cube = create_hexahedron(radius=100.0)
        pts = project_polyhedron(cube, rx_deg=0.0, ry_deg=0.0, rz_deg=0.0, projection_type="ortho")
        for v, (px, py) in zip(cube.vertices, pts):
            self.assertAlmostEqual(px, v.x, places=6)
            self.assertAlmostEqual(py, v.y, places=6)

    def test_central_projection_matches_analytic_formula(self):
        cube = create_hexahedron(radius=100.0)
        d = 400.0
        cam_z = 500.0
        pts = project_polyhedron(
            cube, rx_deg=0.0, ry_deg=0.0, rz_deg=0.0,
            projection_type="central", d=d, camera_z=cam_z,
        )
        for v, (px, py) in zip(cube.vertices, pts):
            z = v.z + cam_z
            expected_x = d * v.x / z
            expected_y = d * v.y / z
            self.assertAlmostEqual(px, expected_x, places=6)
            self.assertAlmostEqual(py, expected_y, places=6)

    def test_central_projection_perspective_foreshortening(self):
        # В центральной проекции ближняя грань (меньше z) должна быть шире дальней грани (больше z)
        cube = create_hexahedron(radius=100.0)
        pts = project_polyhedron(
            cube, rx_deg=0.0, ry_deg=0.0, rz_deg=0.0,
            projection_type="central", d=350.0, camera_z=400.0,
        )
        near_xs = [pts[i][0] for i, v in enumerate(cube.vertices) if v.z < 0]
        far_xs = [pts[i][0] for i, v in enumerate(cube.vertices) if v.z > 0]
        near_width = max(near_xs) - min(near_xs)
        far_width = max(far_xs) - min(far_xs)
        self.assertGreater(near_width, far_width)


if __name__ == "__main__":
    unittest.main()
