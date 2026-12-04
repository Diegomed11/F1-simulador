"""Renderiza las mismas personas de Blender para el nivel de detalle lejano del visor."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
destino = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(
    str(ROOT / "assets/blender/monza_2024.blend"), link=False
) as (src, dst):
    dst.meshes = [n for n in src.meshes if n.startswith("Afición ")]
disponibles = {}
for m in dst.meshes:
    if m and m.materials and "publico" in m.materials[0]:
        disponibles[int(m.materials[0]["publico"])] = m
if len(disponibles) != 18:
    raise ValueError("Faltan variantes de la tribuna")
paso = 1.17
for i, m in disponibles.items():
    for cara in range(2):
        k = i + 18 * cara
        fila, col = divmod(k, 6)
        o = bpy.data.objects.new("Asiento", m)
        scene.collection.objects.link(o)
        o.rotation_euler.z = 0.94 * cara
        o.location = ((col - 2.5) * paso, 0, (2.5 - fila) * paso - 0.51)
cam = bpy.data.cameras.new("Atlas de la tribuna")
obj = bpy.data.objects.new("Cámara", cam)
scene.collection.objects.link(obj)
cam.type = "ORTHO"
cam.ortho_scale = 6 * paso
obj.location = (0, -10, 0)
obj.rotation_euler = (Vector((0, 1, 0))).to_track_quat("-Z", "Y").to_euler()
scene.camera = obj
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.render.film_transparent = True
mundo = bpy.data.worlds.new("Exterior")
scene.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes.get("Background").inputs[0].default_value = (0.75, 0.81, 0.87, 1)
mundo.node_tree.nodes.get("Background").inputs[1].default_value = 0.88
l = bpy.data.lights.new("Luz", "SUN")
l.energy = 3
l.angle = 0.18
o = bpy.data.objects.new("Luz", l)
scene.collection.objects.link(o)
o.rotation_euler = Vector((0.65, 1, -1.3)).to_track_quat("-Z", "Y").to_euler()
scene.render.resolution_x = 768
scene.render.resolution_y = 768
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = str(destino)
bpy.ops.render.render(write_still=True)
