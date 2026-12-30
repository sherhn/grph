"""Лабораторная работа №16: прорисовка OBJ-модели с материалами из MTL-файла."""

import math
import os
import tkinter as tk

CANVAS_SIZE = 900, 640
YAW, PITCH = 148.0, 22.0
DEFAULT_COLOR = (1.0, 1.0, 1.0)


def load_mtl(path):
    materials = {}
    if not os.path.exists(path):
        return materials
    name = None
    with open(path, encoding="utf-8") as file:
        for line in file:
            parts = line.split()
            if not parts:
                continue
            if parts[0] == "newmtl":
                name = parts[1]
                materials[name] = DEFAULT_COLOR
            elif parts[0] == "Kd" and name is not None:
                materials[name] = tuple(float(v) for v in parts[1:4])
    return materials


def load_obj(path):
    vertices, faces = [], []
    mtllib, material = None, None
    with open(path, encoding="utf-8") as file:
        for line in file:
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if parts[0] == "v":
                vertices.append(tuple(float(v) for v in parts[1:4]))
            elif parts[0] == "usemtl":
                material = parts[1]
            elif parts[0] == "mtllib":
                mtllib = parts[1]
            elif parts[0] == "f":
                faces.append((material, [int(p.split("/")[0]) for p in parts[1:]]))
    return vertices, faces, mtllib


def rotate(point, yaw, pitch):
    x, y, z = point
    ca, sa = math.cos(yaw), math.sin(yaw)
    x, z = x * ca + z * sa, -x * sa + z * ca
    cp, sp = math.cos(pitch), math.sin(pitch)
    y, z = y * cp - z * sp, y * sp + z * cp
    return x, y, z


def draw(canvas, vertices, faces, materials):
    width, height = canvas.winfo_width(), canvas.winfo_height()
    pts = [rotate(v, math.radians(YAW), math.radians(PITCH)) for v in vertices]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    scale = min(width, height) * 0.7 / span
    cx, cy = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
    screen = [(width / 2 + (p[0] - cx) * scale, height / 2 - (p[1] - cy) * scale) for p in pts]
    faces.sort(key=lambda face: sum(pts[i - 1][2] for i in face[1]))
    for material, indices in faces:
        rgb = materials.get(material, DEFAULT_COLOR)
        fill = "#%02x%02x%02x" % tuple(int(round(c * 255)) for c in rgb)
        coords = [c for i in indices for c in screen[i - 1]]
        canvas.create_polygon(coords, fill=fill, outline="black")


def create_window():
    here = os.path.dirname(os.path.abspath(__file__))
    vertices, faces, mtllib = load_obj(os.path.join(here, "model.obj"))
    materials = load_mtl(os.path.join(here, mtllib)) if mtllib else {}
    root = tk.Tk()
    root.title("Лабораторная работа №16 – Форматы хранения 3D графики (материалы MTL)")
    canvas = tk.Canvas(root, width=CANVAS_SIZE[0], height=CANVAS_SIZE[1], bg="white",
                       highlightthickness=0)
    canvas.pack()
    root.update()
    draw(canvas, vertices, faces, materials)
    return root, canvas


def main():
    create_window()[0].mainloop()


if __name__ == "__main__":
    main()
