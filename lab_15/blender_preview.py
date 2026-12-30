"""
Предпросмотр OBJ-файлов в Blender: проверка моделей, сохраненных программами
лабораторных работ №11, №12 и №14 (лабораторная работа №15 «Форматы хранения 3D графики»).

Скрипт запускается в фоновом режиме Blender, окно не открывается:

    blender --background --factory-startup --python blender_preview.py -- модель.obj вид.png [psi] [phi]

psi (поворот вокруг вертикальной оси) и phi (наклон) задают ракурс в градусах,
по умолчанию psi = -32, phi = 22. Для каждого объекта печатается строка PREVIEW
с числом вершин, ребер и граней импортированной сетки, после чего сохраняется
ортогональная проекция: грани залиты серым, ребра граней и ломаные (записи l)
показаны темными линиями.
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

IMAGE_SIZE = (1000, 750)
WIRE_FRACTION = 0.005      # толщина линий в долях радиуса модели
TUBE_SIDES = 8             # число сторон трубки, которая заменяет ломаную линию


def import_obj(path):
    """Импортирует OBJ и возвращает созданные объекты-сетки."""
    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=path)
    bpy.context.view_layer.update()
    return [obj for obj in bpy.data.objects if obj not in before and obj.type == "MESH"]


def bounding_sphere(objects):
    """Центр и радиус сферы, описанной вокруг всех вершин объектов."""
    points = [obj.matrix_world @ vertex.co for obj in objects for vertex in obj.data.vertices]
    lows = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    highs = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return (lows + highs) / 2.0, max((highs - lows).length / 2.0, 1e-9)


def make_material(name, color):
    """Матовый материал заданного цвета."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.9
    return mat


def loose_edges(mesh):
    """Ребра, не принадлежащие ни одной грани (в файле OBJ они записаны строками l)."""
    used = set()
    for polygon in mesh.polygons:
        vertices = polygon.vertices[:]
        for a, b in zip(vertices, vertices[1:] + vertices[:1]):
            used.add((a, b) if a < b else (b, a))
    return [edge for edge in mesh.edges if tuple(sorted(edge.vertices)) not in used]


def build_tubes(obj, edges, radius, mat):
    """Заменяет отдельные ребра тонкими трубками: без граней линии в рендере не видны."""
    mesh = bmesh.new()
    world = obj.matrix_world
    for edge in edges:
        start = world @ obj.data.vertices[edge.vertices[0]].co
        end = world @ obj.data.vertices[edge.vertices[1]].co
        axis = end - start
        if axis.length_squared <= (radius * 0.01) ** 2:
            continue
        axis.normalize()
        guide = Vector((0.0, 0.0, 1.0)) if abs(axis.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        u = axis.cross(guide).normalized()
        v = axis.cross(u).normalized()
        rings = []
        for center in (start, end):
            rings.append([
                mesh.verts.new(center + radius * (u * math.cos(angle) + v * math.sin(angle)))
                for angle in (2.0 * math.pi * k / TUBE_SIDES for k in range(TUBE_SIDES))
            ])
        for k in range(TUBE_SIDES):
            nxt = (k + 1) % TUBE_SIDES
            mesh.faces.new((rings[0][k], rings[0][nxt], rings[1][nxt], rings[1][k]))

    data = bpy.data.meshes.new(obj.name + "Lines")
    mesh.to_mesh(data)
    mesh.free()
    data.materials.append(mat)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(obj.name + "Lines", data))


def add_wire(obj, thickness):
    """Модификатор «Каркас»: вдоль ребер граней добавляются тонкие линии."""
    modifier = obj.modifiers.new("Wire", "WIREFRAME")
    modifier.thickness = thickness
    modifier.offset = 0.0            # линия одинаково выступает по обе стороны грани
    modifier.use_replace = False     # исходные грани остаются
    modifier.use_boundary = True
    modifier.use_even_offset = False
    modifier.use_relative_offset = False
    modifier.material_offset = 1     # линии используют второй материал объекта


def render(path, image_path, yaw_deg, pitch_deg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects = import_obj(path)
    if not objects:
        raise RuntimeError(f"В файле {path} нет объектов")

    surface_mat = make_material("Surface", (0.70, 0.73, 0.78))
    line_mat = make_material("Lines", (0.03, 0.04, 0.06))
    center, radius = bounding_sphere(objects)
    for obj in objects:
        mesh = obj.data
        print(
            f"PREVIEW {os.path.basename(path)}: o {obj.name}: "
            f"vertices {len(mesh.vertices)}, edges {len(mesh.edges)}, faces {len(mesh.polygons)}"
        )
        if mesh.polygons:
            mesh.materials.append(surface_mat)
            mesh.materials.append(line_mat)
            add_wire(obj, radius * WIRE_FRACTION)
        loose = loose_edges(mesh)
        if loose:
            scale = 1.4 if not mesh.polygons else 0.7
            build_tubes(obj, loose, radius * WIRE_FRACTION * scale, line_mat)

    yaw, pitch = math.radians(yaw_deg), math.radians(pitch_deg)
    direction = Vector((
        math.sin(yaw) * math.cos(pitch),
        -math.cos(yaw) * math.cos(pitch),
        math.sin(pitch),
    ))
    camera_data = bpy.data.cameras.new("Camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = radius * 2.5
    camera_data.clip_start = radius * 0.01
    camera_data.clip_end = radius * 100.0
    camera = bpy.data.objects.new("Camera", camera_data)
    camera.location = center + direction * radius * 3.0
    camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(camera)

    sun_data = bpy.data.lights.new("Sun", type="SUN")
    sun_data.energy = 1.8
    sun = bpy.data.objects.new("Sun", sun_data)
    sun.rotation_euler = (math.radians(50.0), 0.0, math.radians(-35.0))
    bpy.context.scene.collection.objects.link(sun)

    scene = bpy.context.scene
    scene.camera = camera
    world = bpy.data.worlds.new("World")
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    lighting = nodes["Background"]
    lighting.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    lighting.inputs["Strength"].default_value = 0.55
    visible = nodes.new("ShaderNodeBackground")
    visible.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    mix = nodes.new("ShaderNodeMixShader")
    links.new(lighting.outputs["Background"], mix.inputs[1])
    links.new(visible.outputs["Background"], mix.inputs[2])
    links.new(nodes.new("ShaderNodeLightPath").outputs["Is Camera Ray"], mix.inputs["Fac"])
    links.new(mix.outputs["Shader"], nodes["World Output"].inputs["Surface"])
    scene.world = world

    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = IMAGE_SIZE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = image_path
    bpy.ops.render.render(write_still=True)
    print(f"PREVIEW сохранен: {image_path}")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    if len(args) < 2:
        raise SystemExit("Ожидается: модель.obj вид.png [psi] [phi]")
    yaw = float(args[2]) if len(args) > 2 else -32.0
    pitch = float(args[3]) if len(args) > 3 else 22.0
    render(args[0], args[1], yaw, pitch)


main()
