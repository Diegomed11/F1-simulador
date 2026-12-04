"""Escena aérea registrada de Monza. Ejecutar con Blender en segundo plano."""

import json
import math
import subprocess
import tempfile
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MATERIALES = ROOT / "assets/blender/texturas"
PUBLICO = ROOT / "web/public/models"
registro = json.loads((PUBLICO / "parque/registro.json").read_text(encoding="utf8"))
w, h = registro["ancho"], registro["alto"]
transformacion = np.array(registro["afin"])
inversa = np.linalg.inv(transformacion[:, :2])


def mundo(px, py, altura):
    x, z = inversa @ (np.array([px, py]) - transformacion[:, 2])
    return (x, -z, altura)


def construir(nombre, vertices, caras, uvs, mat):
    m = bpy.data.meshes.new(nombre)
    m.from_pydata(vertices, [], caras)
    m.materials.append(mat)
    if uvs:
        uv = m.uv_layers.new(name="Proyección AGEA")
        indices = np.empty(len(m.loops), dtype=np.int32)
        m.loops.foreach_get("vertex_index", indices)
        uv.data.foreach_set("uv", np.asarray(uvs, dtype=np.float32)[indices].ravel())
    m.update()
    obj = bpy.data.objects.new(nombre, m)
    bpy.context.collection.objects.link(obj)
    obj["ortofoto"] = True
    return obj


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "Monza · vuelo AGEA 2024"
scene["atribucion"] = registro["credito"]
scene["licencia"] = "https://creativecommons.org/licenses/by/4.0/"
imagen = bpy.data.images.load(str(MATERIALES / "parque_2024.jpg"))
imagen.pack()
mat = bpy.data.materials.new("AGEA · ortofoto 2024")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.remove(nt.nodes.get("Principled BSDF"))
foto = nt.nodes.new("ShaderNodeTexImage")
foto.image = imagen
emision = nt.nodes.new("ShaderNodeEmission")
nt.links.new(foto.outputs["Color"], emision.inputs["Color"])
nt.links.new(emision.outputs[0], nt.nodes.get("Material Output").inputs["Surface"])
dosel = bpy.data.images.load(str(MATERIALES / "dosel.png"))
dosel.colorspace_settings.name = "Non-Color"
pw, ph = dosel.size
valores = np.empty(pw * ph * 4, dtype=np.float32)
dosel.pixels.foreach_get(valores)
alturas = np.flipud(valores.reshape(ph, pw, 4)[:, :, 0]) * 25.5
bpy.data.images.remove(dosel)
# Malla común a todas las escalas. El suelo se mantiene por debajo de los monoplazas.
for j in range(8):
    for i in range(7):
        vertices = []
        uvs = []
        caras = []
        for fila in range(33):
            v = (j + fila / 32) / 8
            for col in range(33):
                u = (i + col / 32) / 7
                z = float(alturas[round(v * (ph - 1)), round(u * (pw - 1))]) - 0.65
                vertices.append(mundo(u * w, v * h, z))
                uvs.append((u, 1 - v))
                if fila and col:
                    n = fila * 33 + col
                    caras.append((n, n - 33, n - 34, n - 1))
        terreno = construir(f"Parcela {i}-{j}", vertices, caras, uvs, mat)
        terreno["parcela"] = [i, j]
        terreno["atribucion"] = registro["credito"]


def acabado(nombre, rgb, metal=0, brillo=0.6):
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = m.diffuse_color
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = brillo
    return m


pared = acabado("Hormigón y persianas", (0.19, 0.21, 0.20))
vidrio = acabado("Vidriera de hospitalidad", (0.052, 0.101, 0.113), 0.38, 0.21)
metal = acabado("Montantes y cornisa", (0.21, 0.24, 0.24), 0.46, 0.42)
garaje = acabado("Interior de garaje", (0.036, 0.041, 0.042))
for i, (poligono, altura) in enumerate(registro["tejados"]):
    techo = [mundo(x, y, altura) for x, y in poligono]
    base = [mundo(x, y, -0.65) for x, y in poligono]
    o = construir(
        f"Cubierta {i + 1:02}",
        techo,
        [(3, 2, 1, 0)],
        [(x / w, 1 - y / h) for x, y in poligono],
        mat,
    )
    o["centro_cubierta"] = [
        sum(x for x, y in poligono) / 4 / w,
        sum(y for x, y in poligono) / 4 / h,
    ]
    construir(
        f"Fachada {i + 1:02}",
        techo + base,
        [(j, (j + 1) % 4, 4 + (j + 1) % 4, 4 + j) for j in range(4)],
        None,
        pared,
    )
    # Las divisiones del edificio son una reconstrucción artística a partir de la cubierta.
    for j in range(4):
        a = np.array(base[j])
        b = np.array(base[(j + 1) % 4])
        longitud = np.linalg.norm(b - a)
        direccion = (b - a) / longitud
        fuera = np.array([-direccion[1], direccion[0], 0]) * 0.16
        if longitud < 26:
            continue

        def banda(nombre, inicio, fin, z0, z1, fondo, m):
            pts = [
                tuple(a + direccion * d + fondo + np.array([0, 0, z + 0.65]))
                for d, z in ((inicio, z0), (fin, z0), (fin, z1), (inicio, z1))
            ]
            construir(nombre, pts, [(0, 1, 2, 3)], None, m)

        banda(
            "Franja de vidrio",
            0.5,
            longitud - 0.5,
            altura * 0.52,
            altura * 0.87,
            fuera,
            vidrio,
        )
        banda(
            "Cornisa metálica", 0, longitud, altura - 0.58, altura - 0.22, fuera, metal
        )
        for d in np.arange(2, longitud - 1, 5.1):
            banda(
                "Montante",
                d,
                d + 0.18,
                altura * 0.52,
                altura * 0.87,
                fuera * 1.2,
                metal,
            )
        if i in (0, 1):
            for d in np.arange(1, longitud - 6, 8.2):
                banda("Portón de boxes", d, d + 6.8, 0.1, altura * 0.34, fuera, garaje)
# Los detalles de fachada comparten malla por material para evitar cientos de llamadas de dibujo.
for m in (pared, vidrio, metal, garaje):
    objetos = [
        o
        for o in scene.objects
        if o.type == "MESH" and o.data.materials and o.data.materials[0] == m
    ]
    if objetos:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objetos:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objetos[0]
        bpy.ops.object.join()
        objetos[0].name = m.name
# La recta del Serraglio pasa por debajo del óvalo. Puntos digitados en el mosaico z17.
centros = np.array(
    [
        (0, 164),
        (54, 158),
        (96, 159),
        (139, 165),
        (186, 177),
        (228, 194),
        (264, 212),
        (292, 229),
        (317, 250),
        (339, 270),
        (357, 291),
        (374, 312),
        (389, 333),
        (403, 356),
        (414, 383),
        (425, 412),
        (434, 448),
        (438, 481),
        (438, 517),
    ],
    dtype=float,
) + [1720, 1350]
acum = np.r_[0, np.cumsum(np.linalg.norm(np.diff(centros, axis=0), axis=1))]
verts = []
uvs = []
caras = []
cantiles = []
laterales = []
for i, (px, py) in enumerate(centros):
    tangente = centros[min(i + 1, len(centros) - 1)] - centros[max(0, i - 1)]
    n = np.array([-tangente[1], tangente[0]]) / np.linalg.norm(tangente)
    viaducto = math.exp(-(((acum[i] - acum[10]) / 120) ** 2))
    bordes = []
    for j, k in enumerate((-1, -0.5, 0, 0.5, 1)):
        u, v = np.array([px, py]) + n * (8.7 * k)
        cota = 0.17 + 6.6 * viaducto + (1.65 * k + 0.9 * k * k) * viaducto
        xyz = mundo(u, v, cota)
        verts.append(xyz)
        uvs.append((u / w, 1 - v / h))
        if abs(k) == 1:
            bordes.append(xyz)
        if i and j:
            q = 5 * i + j
            caras.append((q, q - 1, q - 6, q - 5))
    laterales.append(bordes)
o = construir("Serraglio · calzada peraltada del óvalo", verts, caras, uvs, mat)
o["monumento"] = True
o["oculta_coches"] = True


def solido(nombre, vertices, caras, m):
    o = construir(nombre, vertices, caras, None, m)
    o["monumento"] = True
    return o


for j in (0, 1):
    vs = []
    fs = []
    for i, bordes in enumerate(laterales):
        x, y, z = bordes[j]
        vs.extend([(x, y, z), (x, y, z - 0.68)])
        if i:
            fs.append((i * 2 - 2, i * 2 - 1, i * 2 + 1, i * 2))
    solido("Serraglio · canto del viaducto", vs, fs, pared)
for i in (6, 8, 12, 14):
    a, b = laterales[i]
    a = np.array(a)
    b = np.array(b)
    u = (b - a)[:2]
    u /= np.linalg.norm(u)
    for f in (0.13, 0.87):
        x, y, z = a * (1 - f) + b * f
        p = [
            (x + dx * u[0] - dy * u[1], y + dx * u[1] + dy * u[0], hh)
            for hh in (-0.4, z - 0.57)
            for dx, dy in ((-0.58, -0.69), (0.58, -0.69), (0.58, 0.69), (-0.58, 0.69))
        ]
        solido(
            "Serraglio · pilas de hormigón",
            p,
            [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
            pared,
        )

# Plataforma circular y pasarela de meta visibles en el vuelo, con estructura de acero interpretada.
podio = np.array(mundo(1307.1, 2744, 0))
pasarela = np.array(mundo(1325.9, 2745.3, 0))
n = 48
base = []
baranda = []
barras = []
uvs = []
for j in range(n):
    a = j * 2 * math.pi / n
    x = podio[0] + 5.13 * math.cos(a)
    y = podio[1] + 5.13 * math.sin(a)
    base.extend([(x, y, 8.0), (x, y, 8.7)])
    baranda.extend([(x, y, 9.68), (x, y, 9.81)])
    if j % 2 == 0:
        dx = 0.051 * math.sin(a)
        dy = -0.051 * math.cos(a)
        barras.extend(
            [
                (x - dx, y - dy, 8.7),
                (x + dx, y + dy, 8.7),
                (x + dx, y + dy, 9.75),
                (x - dx, y - dy, 9.75),
            ]
        )
caras = [(2 * j, 2 * ((j + 1) % n), 2 * ((j + 1) % n) + 1, 2 * j + 1) for j in range(n)]
solido("Podio · plataforma", base, caras + [tuple(range(1, 2 * n, 2))], metal)
solido("Podio · pasamanos", baranda, caras, metal)
solido(
    "Podio · balaustres",
    barras,
    [(j, j + 1, j + 2, j + 3) for j in range(0, len(barras), 4)],
    metal,
)
t = pasarela - podio
t = t / np.linalg.norm(t)
lat = np.array([-t[1], t[0], 0])
v = [
    tuple(p + lat * k + np.array([0, 0, z]))
    for z in (8.03, 8.65)
    for p, k in (
        (podio + t * 4, -1.05),
        (pasarela, -1.05),
        (pasarela, 1.05),
        (podio + t * 4, 1.05),
    )
]
solido(
    "Podio · acceso desde boxes", v, [(4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6)], metal
)

camara = bpy.data.cameras.new("Ortofoto oblicua")
camara.type = "ORTHO"
camara.ortho_scale = 2650
camara.clip_end = 9000
obj = bpy.data.objects.new("Panorámica de Monza", camara)
scene.collection.objects.link(obj)
obj.location = (2200, -480, 5100)
obj.rotation_euler = (-obj.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = obj
scene.render.resolution_x = 1600
scene.render.resolution_y = 1100
scene.view_settings.view_transform = "Standard"
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        espacio = area.spaces.active
        espacio.clip_end = 12000
        espacio.region_3d.view_perspective = "CAMERA"
        espacio.shading.color_type = "TEXTURE"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(
    filepath=str(ROOT / "assets/blender/parque_monza.blend"), compress=True
)
with tempfile.TemporaryDirectory(dir=PUBLICO.parent) as tmp:
    destino = Path(tmp) / "parque.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(destino),
        export_format="GLB",
        export_extras=True,
        export_animations=False,
        export_cameras=False,
    )
    subprocess.run(
        [
            "node",
            str(ROOT / "web/node_modules/gltfpack/cli.js"),
            "-i",
            str(destino),
            "-o",
            str(PUBLICO / "parque_monza.glb"),
            "-cc",
            "-ce",
            "ext",
            "-kn",
            "-ke",
            "-km",
            "-noq",
        ],
        check=True,
    )
