"""
Математическое ядро для лабораторной работы №11 «Проективные преобразования».

Вариант 2 (12 по циклу из 10 вариантов): гексаэдр и додекаэдр.
Реализует:
- Генерацию каркасных моделей гексаэдра (куба) и додекаэдра;
- Матрицы видовых и проективных преобразований 4x4 в однородных координатах;
- Центральную (перспективную) и ортогональную проекции (по методическим указаниям).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Tuple

Mat4 = List[List[float]]


@dataclass(frozen=True)
class Vec3:
    x: float
    y: float
    z: float


@dataclass
class Polyhedron:
    name: str
    vertices: List[Vec3]
    edges: List[Tuple[int, int]]


def _normalize_vertices(verts: List[Vec3], radius: float) -> List[Vec3]:
    """Нормирует вершины на единый радиус описанной сферы."""
    out: List[Vec3] = []
    for v in verts:
        length = math.sqrt(v.x * v.x + v.y * v.y + v.z * v.z)
        if length < 1e-12:
            out.append(Vec3(0.0, 0.0, 0.0))
        else:
            k = radius / length
            out.append(Vec3(v.x * k, v.y * k, v.z * k))
    return out


def _edges_by_min_distance(verts: List[Vec3], tol: float = 1e-4) -> List[Tuple[int, int]]:
    """Находит все ребра правильного многогранника как пары вершин на минимальном расстоянии."""
    n = len(verts)
    min_d2 = float("inf")
    for i in range(n):
        for j in range(i + 1, n):
            dx = verts[i].x - verts[j].x
            dy = verts[i].y - verts[j].y
            dz = verts[i].z - verts[j].z
            d2 = dx * dx + dy * dy + dz * dz
            if 1e-9 < d2 < min_d2:
                min_d2 = d2

    edges: List[Tuple[int, int]] = []
    threshold = min_d2 * (1.0 + tol)
    for i in range(n):
        for j in range(i + 1, n):
            dx = verts[i].x - verts[j].x
            dy = verts[i].y - verts[j].y
            dz = verts[i].z - verts[j].z
            d2 = dx * dx + dy * dy + dz * dz
            if d2 <= threshold:
                edges.append((i, j))
    return edges


def create_hexahedron(radius: float = 130.0) -> Polyhedron:
    """Создает каркасную модель гексаэдра (куба): 8 вершин, 12 ребер."""
    raw = [
        Vec3(sx, sy, sz)
        for sx in (-1.0, 1.0)
        for sy in (-1.0, 1.0)
        for sz in (-1.0, 1.0)
    ]
    verts = _normalize_vertices(raw, radius)
    edges = _edges_by_min_distance(verts)
    return Polyhedron(name="Гексаэдр", vertices=verts, edges=edges)


def create_dodecahedron(radius: float = 130.0) -> Polyhedron:
    """Создает каркасную модель додекаэдра: 20 вершин, 30 ребер."""
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    inv_phi = 1.0 / phi

    raw: List[Vec3] = []
    # (±1, ±1, ±1)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                raw.append(Vec3(sx, sy, sz))

    # (0, ±1/phi, ±phi)
    for sy in (-inv_phi, inv_phi):
        for sz in (-phi, phi):
            raw.append(Vec3(0.0, sy, sz))

    # (±1/phi, ±phi, 0)
    for sx in (-inv_phi, inv_phi):
        for sy in (-phi, phi):
            raw.append(Vec3(sx, sy, 0.0))

    # (±phi, 0, ±1/phi)
    for sx in (-phi, phi):
        for sz in (-inv_phi, inv_phi):
            raw.append(Vec3(sx, 0.0, sz))

    verts = _normalize_vertices(raw, radius)
    edges = _edges_by_min_distance(verts)
    return Polyhedron(name="Додекаэдр", vertices=verts, edges=edges)


# ---------------------------------------------------------------------------
# Матрицы 4x4 в однородных координатах (строка-вектор [x, y, z, 1] * M)
# ---------------------------------------------------------------------------

def mat4_identity() -> Mat4:
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_mul(a: Mat4, b: Mat4) -> Mat4:
    res = [[0.0] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            res[i][j] = (
                a[i][0] * b[0][j]
                + a[i][1] * b[1][j]
                + a[i][2] * b[2][j]
                + a[i][3] * b[3][j]
            )
    return res


def mat4_rotation_x(deg: float) -> Mat4:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0,   c,   s, 0.0],
        [0.0,  -s,   c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_rotation_y(deg: float) -> Mat4:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return [
        [  c, 0.0,  -s, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [  s, 0.0,   c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_rotation_z(deg: float) -> Mat4:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return [
        [  c,   s, 0.0, 0.0],
        [ -s,   c, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_translation(tx: float, ty: float, tz: float) -> Mat4:
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [ tx,  ty,  tz, 1.0],
    ]


def mat4_perspective(d: float) -> Mat4:
    """
    Матрица центральной (перспективной) проекции на плоскость z = d (стр. 8 методички):
      M_центр = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 1/d], [0, 0, 0, 0]]
    """
    inv_d = 1.0 / max(1e-6, float(d))
    return [
        [1.0, 0.0, 0.0,   0.0],
        [0.0, 1.0, 0.0,   0.0],
        [0.0, 0.0, 1.0, inv_d],
        [0.0, 0.0, 0.0,   0.0],
    ]


def mat4_orthographic() -> Mat4:
    """
    Матрица ортогональной (параллельной) проекции вдоль оси Z на плоскость z = 0:
      P_z = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 0], [0, 0, 0, 1]]
    """
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def _mul_vec4_mat4(v: Vec3, m: Mat4) -> Tuple[float, float, float, float]:
    x = v.x * m[0][0] + v.y * m[1][0] + v.z * m[2][0] + m[3][0]
    y = v.x * m[0][1] + v.y * m[1][1] + v.z * m[2][1] + m[3][1]
    z = v.x * m[0][2] + v.y * m[1][2] + v.z * m[2][2] + m[3][2]
    w = v.x * m[0][3] + v.y * m[1][3] + v.z * m[2][3] + m[3][3]
    return x, y, z, w


def project_polyhedron(
    poly: Polyhedron,
    rx_deg: float,
    ry_deg: float,
    rz_deg: float,
    projection_type: str = "central",
    d: float = 400.0,
    camera_z: float = 420.0,
) -> List[Tuple[float, float]]:
    """
    Проецирует вершины многогранника в двумерные координаты экрана (xp, yp):
    - projection_type == "central": центральная (перспективная) проекция;
    - projection_type == "ortho": ортогональная (параллельная) проекция.
    """
    model = mat4_mul(mat4_rotation_y(ry_deg), mat4_rotation_x(rx_deg))
    if abs(rz_deg) > 1e-9:
        model = mat4_mul(model, mat4_rotation_z(rz_deg))

    if projection_type == "central":
        view = mat4_mul(model, mat4_translation(0.0, 0.0, camera_z))
        full = mat4_mul(view, mat4_perspective(d))
    else:
        full = mat4_mul(model, mat4_orthographic())

    projected: List[Tuple[float, float]] = []
    for v in poly.vertices:
        x, y, _z, w = _mul_vec4_mat4(v, full)
        if abs(w) < 1e-6:
            w = 1e-6 if w >= 0 else -1e-6
        projected.append((x / w, y / w))
    return projected


# ---------------------------------------------------------------------------
# Сохранение 3D объекта в формате OBJ (лабораторная работа №15)
# ---------------------------------------------------------------------------

def _obj_num(value):
    text = f"{value:.6f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _sub(a, b):
    return Vec3(a.x - b.x, a.y - b.y, a.z - b.z)


def _dot(a, b):
    return a.x * b.x + a.y * b.y + a.z * b.z


def _cross(a, b):
    return Vec3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x)


def _face_vertices(vertices, face, normal):
    size = len(face)
    center = Vec3(
        sum(vertices[i].x for i in face) / size,
        sum(vertices[i].y for i in face) / size,
        sum(vertices[i].z for i in face) / size,
    )
    x = _sub(vertices[face[0]], center)
    y = _cross(normal, x)

    def angle(i):
        radius = _sub(vertices[i], center)
        return math.atan2(_dot(radius, y), _dot(radius, x))

    return sorted(face, key=angle)


def polyhedron_faces(vertices, edges):
    """Грани выпуклого многогранника по каркасу: плоскость через ребро и еще одну
    вершину, все остальные - в ней или внутри; нормаль наружу, обход против часовой."""
    center = Vec3(
        sum(v.x for v in vertices) / len(vertices),
        sum(v.y for v in vertices) / len(vertices),
        sum(v.z for v in vertices) / len(vertices),
    )
    faces = {}
    for a, b in edges:
        for c in range(len(vertices)):
            if c in (a, b):
                continue
            normal = _cross(_sub(vertices[b], vertices[a]), _sub(vertices[c], vertices[a]))
            length = math.sqrt(_dot(normal, normal))
            if length < 1e-9:
                continue
            if _dot(normal, _sub(vertices[a], center)) < 0:
                normal = Vec3(-normal.x, -normal.y, -normal.z)
            dist = [_dot(normal, _sub(v, vertices[a])) for v in vertices]
            limit = 1e-7 * length
            if max(dist) > limit:
                continue
            face = sorted(i for i, d in enumerate(dist) if d >= -limit)
            if frozenset(face) not in faces:
                faces[frozenset(face)] = _face_vertices(vertices, face, normal)
    return list(faces.values())


def polyhedron_to_obj(poly, name):
    lines = [f"# {poly.name}", f"o {name}"]
    for v in poly.vertices:
        lines.append(f"v {_obj_num(v.x)} {_obj_num(v.y)} {_obj_num(v.z)}")
    for i, j in poly.edges:
        lines.append(f"l {i + 1} {j + 1}")
    for face in polyhedron_faces(poly.vertices, poly.edges):
        lines.append("f " + " ".join(str(i + 1) for i in face))
    return "\n".join(lines) + "\n"
