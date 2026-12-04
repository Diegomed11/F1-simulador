"""Hornea seis vistas de dos árboles CC0 para el bosque durante la carrera."""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

cache = Path(sys.argv[sys.argv.index("--") + 1])
for especie in ("tree_small_02", "island_tree_02"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(cache / especie / (especie + ".gltf")))
    mallas = [o for o in scene.objects if o.type == "MESH"]
    esquinas = [o.matrix_world @ Vector(v) for o in mallas for v in o.bound_box]
    mini = Vector(tuple(min(p[k] for p in esquinas) for k in range(3)))
    maxi = Vector(tuple(max(p[k] for p in esquinas) for k in range(3)))
    centro = (mini + maxi) * 0.5
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 16
    scene.render.film_transparent = True
    world = bpy.data.worlds.new("Luz exterior")
    scene.world = world
    world.use_nodes = True
    mundo = world.node_tree.nodes.get("Background")
    mundo.inputs[0].default_value = (0.78, 0.86, 1, 1)
    mundo.inputs[1].default_value = 0.85
    sol = bpy.data.lights.new("Sol sobre el parque", "SUN")
    sol.energy = 3.4
    sol.angle = math.radians(3)
    luz = bpy.data.objects.new("Sol", sol)
    scene.collection.objects.link(luz)
    cam = bpy.data.cameras.new("Vista de follaje")
    obj = bpy.data.objects.new("Cámara", cam)
    scene.collection.objects.link(obj)
    cam.type = "ORTHO"
    cam.ortho_scale = (
        max(maxi.z - mini.z, math.hypot(maxi.x - mini.x, maxi.y - mini.y) * 0.88) * 1.03
    )
    scene.camera = obj
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    for i in range(6):
        a = i * math.tau / 6
        mirada = Vector((math.cos(a), math.sin(a), 0.018))
        obj.location = centro + mirada * cam.ortho_scale * 2
        obj.rotation_euler = (-mirada).to_track_quat("-Z", "Y").to_euler()
        luz.rotation_euler = (
            (-Vector((math.cos(a + 0.8), math.sin(a + 0.8), 1.05)))
            .to_track_quat("-Z", "Y")
            .to_euler()
        )
        scene.render.filepath = str(cache / f"{especie}-{i}.png")
        bpy.ops.render.render(write_still=True)
