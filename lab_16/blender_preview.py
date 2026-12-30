"""Рендер OBJ-модели с материалами MTL в Blender для отчета лабораторной работы №16.

Запускается в фоновом режиме Blender (окно не открывается):

    blender --background --factory-startup --python blender_preview.py -- model.obj вид.png [psi] [phi]

psi (поворот вокруг вертикальной оси) и phi (наклон) задают ракурс в градусах,
по умолчанию psi = -32, phi = 22. Материалы библиотеки mtl импортер Blender
подключает автоматически, для контроля печатается строка PREVIEW на каждый
материал с цветом Kd.
"""

import math
import os
import sys

import bpy
from mathutils import Vector

IMAGE_SIZE = (1000, 750)


def bounding_sphere(objects):
    points = [obj.matrix_world @ vertex.co for obj in objects for vertex in obj.data.vertices]
    center = Vector((
        sum(p.x for p in points) / len(points),
        sum(p.y for p in points) / len(points),
        sum(p.z for p in points) / len(points),
    ))
    return center, max((p - center).length for p in points)


def render(obj_path, image_path, yaw_deg, pitch_deg):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    before = set(bpy.data.materials)
    bpy.ops.wm.obj_import(filepath=obj_path)
    objects = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    if not objects:
        raise RuntimeError(f"В файле {obj_path} нет объектов")
    for material in bpy.data.materials:
        if material in before:
            continue
        bsdf = material.node_tree.nodes.get("Principled BSDF")
        base = bsdf.inputs["Base Color"].default_value if bsdf else (1.0, 1.0, 1.0, 1.0)
        print(f"PREVIEW материал {material.name}: Kd {base[0]:.4f} {base[1]:.4f} {base[2]:.4f}")
    print(f"PREVIEW {os.path.basename(obj_path)}: "
          f"материалов {len([m for m in bpy.data.materials if m not in before])}")

    center, radius = bounding_sphere(objects)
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
    scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = IMAGE_SIZE
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = image_path
    bpy.ops.render.render(write_still=True)
    print(f"PREVIEW сохранен: {image_path}")


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    if len(args) < 2:
        raise SystemExit("Ожидается: модель.obj вид.png [psi] [phi]")
    render(args[0], args[1], float(args[2]) if len(args) > 2 else -32.0,
           float(args[3]) if len(args) > 3 else 22.0)


main()
