"""Blender 5.x en segundo plano. Ejecutar sobre el .blend del circuito o con -- coche."""

import bisect
import json
import math
import random
import sys
import tempfile
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arte_monza


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web/public/models"
TAU = math.tau
R = random.Random(9590)
GRUPO = "Autodromo · diseño PitWall"
COLORES = {
    "Césped": "79975a",
    "Siega": "87a666",
    "Pradera": "90ab66",
    "Tierra": "8b7652",
    "Grava": "d9bc8b",
    "Piedra": "c6ac83",
    "Verde": "3d9967",
    "Marfil": "ece9d4",
    "Rojo": "ca4438",
    "Asfalto": "414750",
    "Hormigón": "a6aa9e",
    "Sombra": "526368",
    "Acero": "7c8988",
    "Carbón": "2a333b",
    "Cristal": "528792",
    "Teja": "ab6754",
    "Azul": "416d82",
    "Ocre": "e7ac48",
    "Tronco": "65533e",
    "Bosque": "40694a",
    "Hojas": "658642",
    "Brotes": "85a54d",
    "Pino": "477457",
    "Musgo": "567640",
    "Carrocería": "db3937",
    "Acento": "efcd79",
    "Neumático": "202124",
    "Grafito": "353a42",
    "Junta": "494b4b",
    "Caucho": "33353a",
    "Cemento": "a5a59b",
    "Acero galvanizado": "858b88",
    "Cubierta": "b8beb9",
    "Asiento": "647477",
    "Asiento oscuro": "404e52",
    "Grana": "95444a",
    "Tifosi": "bf3c38",
    "Crema": "d4c5a8",
    "Arena": "ab7962",
    "Piel oliva": "b68c69",
    "Piel oscura": "805c4b",
    "Cabello": "4c4039",
    "Pintura blanca": "dedfd5",
    "Pintura roja": "a83337",
    "Banda drenante": "555852",
    "Lentes de salida": "ff4236",
    "Matriz de banderas": "f0bb42",
    "Titanio": "53535b",
    "Llanta": "474e55",
    "Visor": "2b454d",
    "Casco": "f2bc45",
    "Goma": "f7d665",
}


def material(nombre):
    nombre_b = "PW · " + nombre
    mat = bpy.data.materials.get(nombre_b) or bpy.data.materials.new(nombre_b)
    rgb = bytes.fromhex(COLORES[nombre])
    c = [((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / 3294.6 for v in rgb]
    mat.diffuse_color = (*c, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*c, 1)
    bsdf.inputs["Roughness"].default_value = (
        0.43 if nombre in ("Cristal", "Visor", "Carrocería") else 0.86
    )
    if nombre in ("Visor", "Acero", "Llanta", "Carrocería", "Cristal"):
        bsdf.inputs["Metallic"].default_value = {
            "Visor": 0.66,
            "Acero": 0.68,
            "Llanta": 0.64,
            "Carrocería": 0.31,
            "Cristal": 0.28,
        }[nombre]
        bsdf.inputs["Roughness"].default_value = (
            0.24 if nombre in ("Visor", "Cristal", "Carrocería") else 0.4
        )
    if nombre == "Carrocería":
        bsdf.inputs["Coat Weight"].default_value = 0.48
    if nombre in ("Grafito", "Titanio"):
        bsdf.inputs["Metallic"].default_value = 0.58 if nombre == "Titanio" else 0.28
        bsdf.inputs["Roughness"].default_value = 0.32
    if nombre in ("Acento", "Casco"):
        bsdf.inputs["Coat Weight"].default_value = 0.45
        bsdf.inputs["Coat Roughness"].default_value = 0.19
    if nombre in ("Lentes de salida", "Matriz de banderas"):
        bsdf.inputs["Emission Color"].default_value = (*c, 1)
        bsdf.inputs["Emission Strength"].default_value = 2.2
    return mat


class Lote:
    """Una malla editable por familia de piezas, con caras de materiales distintos."""

    def __init__(self):
        self.vertices = []
        self.caras = []
        self.indices = []
        self.materiales = {}

    def forma(self, vertices, caras, color):
        base = len(self.vertices)
        self.vertices.extend(vertices)
        indice = self.materiales.setdefault(color, len(self.materiales))
        for c in caras:
            self.caras.append(tuple(base + i for i in c))
            self.indices.append(indice)

    def caja(self, p, rumbo, largo, ancho, alto, color):
        x, y, z = p
        u, v = math.cos(rumbo), math.sin(rumbo)
        verts = [
            (x + a * u - b * v, y + a * v + b * u, z + h)
            for h in (0, alto)
            for a, b in (
                (-largo / 2, -ancho / 2),
                (largo / 2, -ancho / 2),
                (largo / 2, ancho / 2),
                (-largo / 2, ancho / 2),
            )
        ]
        self.forma(
            verts,
            [
                (3, 2, 1, 0),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            ],
            color,
        )

    def tubo(self, a, b, r, color, caras=8):
        a, b = Vector(a), Vector(b)
        u = (b - a).normalized()
        v = u.cross(
            Vector((0, 0, 1)) if abs(u.z) < 0.88 else Vector((1, 0, 0))
        ).normalized()
        w = u.cross(v)
        self.anillos(
            [
                [
                    p
                    + r
                    * (v * math.cos(i * TAU / caras) + w * math.sin(i * TAU / caras))
                    for i in range(caras)
                ]
                for p in (a, b)
            ],
            color,
        )

    def esferoide(self, p, radios, color, detalle=10):
        x, y, z = p
        rx, ry, rz = radios
        self.anillos(
            [
                [
                    (
                        x + rx * math.cos(a) * math.cos(i * TAU / detalle),
                        y + ry * math.cos(a) * math.sin(i * TAU / detalle),
                        z + rz * math.sin(a),
                    )
                    for i in range(detalle)
                ]
                for a in np.linspace(-1.53, 1.53, max(5, detalle // 2))
            ],
            color,
        )

    def anillos(self, anillos, color):
        n = len(anillos[0])
        caras = [tuple(reversed(range(n)))]
        for j in range(len(anillos) - 1):
            for i in range(n):
                a, b = j * n + i, j * n + (i + 1) % n
                caras.append((a, b, b + n, a + n))
        caras.append(tuple(range((len(anillos) - 1) * n, len(anillos) * n)))
        self.forma([v for fila in anillos for v in fila], caras, color)

    def copa(self, x, y, z, r, h, color, forma):
        n = 7
        ang = R.random() * TAU
        self.anillos(
            [
                [
                    (
                        x + rx * r * math.cos(ang + i * TAU / n + g),
                        y + rx * r * math.sin(ang + i * TAU / n + g),
                        z + dz * h,
                    )
                    for i in range(n)
                ]
                for dz, rx, g in forma
            ],
            color,
        )

    def objeto(self, nombre, coleccion):
        m = bpy.data.meshes.new(nombre)
        m.from_pydata(self.vertices, [], self.caras)
        m.update()
        for mat in self.materiales:
            m.materials.append(material(mat))
        m.polygons.foreach_set("material_index", self.indices)
        o = bpy.data.objects.new(nombre, m)
        coleccion.objects.link(o)
        return o


def coleccion():
    vieja = bpy.data.collections.get(GRUPO)
    if vieja:
        for obj in list(vieja.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(vieja)
    c = bpy.data.collections.new(GRUPO)
    bpy.context.scene.collection.children.link(c)
    return c


def ruta(nombre):
    a = bpy.data.objects[nombre]["puntos_gltf"]
    return [Vector((a[i], -a[i + 2])) for i in range(0, len(a), 3)]


class Camino:
    def __init__(self, puntos):
        self.p = puntos
        self.d = [0.0]
        for a, b in zip(puntos, puntos[1:]):
            self.d.append(self.d[-1] + (b - a).length)
        self.total = self.d[-1]

    def marco(self, s):
        s = max(0, min(self.total, s))
        i = min(len(self.p) - 2, bisect.bisect_right(self.d, s) - 1)
        u = (self.p[i + 1] - self.p[i]).normalized()
        p = self.p[i] + u * (s - self.d[i])
        return p, u, Vector((-u.y, u.x))

    def punto(self, s, offset, z=0):
        p, _, n = self.marco(s)
        q = p + n * offset
        return (q.x, q.y, z)

    def tira(self, lote, a, b, izq, der, z, color, paso=5):
        izq, der = sorted((izq, der))
        largo = max(1, math.ceil((b - a) / paso))
        ds = sorted(
            {
                *(a + (b - a) * i / largo for i in range(largo + 1)),
                *(s for s in self.d if a < s < b),
            }
        )
        vs = [self.punto(s, o, z) for s in ds for o in (izq, der)]
        lote.forma(
            vs, [(i, i + 2, i + 3, i + 1) for i in range(0, len(vs) - 2, 2)], color
        )


def guardar(nombre):
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    es_coche = nombre == "monoplaza"
    cam = bpy.data.cameras.new("Cámara de presentación")
    camara = bpy.data.objects.new("Vista general", cam)
    bpy.data.collections[GRUPO].objects.link(camara)
    camara.location = (5.8, 7.3, 3.6) if es_coche else (1150, -1050, 3570)
    camara.rotation_euler = (-camara.location).to_track_quat("-Z", "Y").to_euler()
    cam.type = "ORTHO"
    cam.ortho_scale = 6.8 if es_coche else 2580
    cam.clip_end = 12000
    scene.camera = camara
    arte_monza.iluminar(scene, bpy.data.collections[GRUPO], es_coche)
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.world = scene.world or bpy.data.worlds.new("Cielo del parque")
    scene.world.color = (0.46, 0.63, 0.69)
    scene.display.shading.background_type = "WORLD"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.30 if es_coche else 0.0
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            espacio = area.spaces.active
            espacio.clip_end = 12000
            espacio.shading.color_type = "MATERIAL"
            espacio.region_3d.view_distance = 7.2 if es_coche else 2850
            espacio.region_3d.view_rotation = camara.rotation_euler.to_quaternion()
            espacio.region_3d.view_location = (0, 0, 0)
            espacio.region_3d.view_perspective = "ORTHO"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(
        filepath=str(ROOT / "assets/blender" / (nombre + ".blend")), compress=True
    )
    if not es_coche:
        for o in list(bpy.data.collections[GRUPO].objects):
            if o.get("solo_blender"):
                bpy.data.objects.remove(o, do_unlink=True)
                continue
            if o.get("solo_panorama"):
                o.hide_render = False
                o.hide_set(False)
        arte_monza.optimizar_exportacion(bpy.data.collections[GRUPO])
    with tempfile.TemporaryDirectory(dir=OUT.parent) as carpeta:
        modelo = Path(carpeta) / (nombre + ".glb")
        bpy.ops.export_scene.gltf(
            filepath=str(modelo),
            export_format="GLB",
            export_gpu_instances=not es_coche,
            export_extras=True,
            export_yup=True,
            export_cameras=False,
            export_lights=False,
            export_animations=False,
        )
        if es_coche:
            modelo.replace(OUT / modelo.name)
        else:
            compacto = Path(carpeta) / "parque.glb"
            subprocess.run(
                [
                    shutil.which("node") or "node",
                    str(ROOT / "web/node_modules/gltfpack/cli.js"),
                    "-i",
                    str(modelo),
                    "-o",
                    str(compacto),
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
            compacto.replace(OUT / modelo.name)
            arte_monza.preparar_circuito_ligero(bpy.data.collections[GRUPO])
            bpy.ops.export_scene.gltf(
                filepath=str(modelo),
                export_format="GLB",
                export_extras=True,
                export_yup=True,
                export_gpu_instances=True,
                export_cameras=False,
                export_lights=False,
                export_animations=False,
            )
            subprocess.run(
                [
                    shutil.which("node") or "node",
                    str(ROOT / "web/node_modules/gltfpack/cli.js"),
                    "-i",
                    str(modelo),
                    "-o",
                    str(compacto),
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
            compacto.replace(OUT / "monza_ligera.glb")


def carril_suavizado(c):
    nodo = bpy.data.objects["Ruta_Pits"]
    archivo = bpy.data.texts.get("Muestreo original del carril.json")
    if archivo is None:
        archivo = bpy.data.texts.new("Muestreo original del carril.json")
        archivo.write(json.dumps(list(nodo["puntos_gltf"])))
    origen = json.loads(archivo.as_string())
    pts = [Vector((origen[i], -origen[i + 2])) for i in range(0, len(origen), 3)]
    servicio = bpy.data.objects["Servicio_Pits"].location.xy
    centro = min(range(len(pts)), key=lambda i: (pts[i] - servicio).length)

    def redondear(puntos):
        # Recortar los vértices del muestreo preservando las anclas del carril.
        for _ in range(3):
            puntos = (
                [puntos[0]]
                + [
                    p
                    for a, b in zip(puntos, puntos[1:])
                    for p in (a.lerp(b, 0.25), a.lerp(b, 0.75))
                ]
                + [puntos[-1]]
            )
        return puntos

    puntos = redondear(pts[:centro] + [servicio])[:-1] + redondear(
        [servicio] + pts[centro + 1 :]
    )
    puntos[0] = pts[0]
    puntos[-1] = pts[-1]
    nodo["puntos_gltf"] = [v for q in puntos for v in (q.x, origen[1], -q.y)]
    # Retener las tres coordenadas exactas de las uniones con S3 y S1.
    valores = list(nodo["puntos_gltf"])
    valores[:3] = origen[:3]
    valores[-3:] = origen[-3:]
    nodo["puntos_gltf"] = valores
    camino = Camino(puntos)
    for nombre, izq, der, z, tono in [
        ("Carril_Pits", -3.5, 3.5, 0.085, "Sombra"),
        ("Linea_pits", 3.28, 3.46, 0.093, "Marfil"),
    ]:
        l = Lote()
        camino.tira(l, 0, camino.total, izq, der, z, tono, 4)
        nueva = l.objeto(nombre + " · superficie", c)
        bpy.data.objects[nombre].data = nueva.data
        bpy.data.objects.remove(nueva, do_unlink=True)
    return camino


def letras(lote, pista, s, texto, z, lateral=0, paso=0.205):
    # Alfabeto de rótulo esmaltado, construido en el propio pórtico.
    fuente = {
        "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
        "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
        "N": ["10001", "11001", "11001", "10101", "10011", "10011", "10001"],
        "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
        "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
        "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
        "5": ["11111", "10000", "10000", "11110", "00001", "00001", "11110"],
        "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    }
    _, u, _ = pista.marco(s)
    ang = math.atan2(u.y, u.x)
    for j, letra in enumerate(texto):
        for f, fila in enumerate(fuente[letra]):
            for i, bit in enumerate(fila):
                if bit == "1":
                    lote.caja(
                        pista.punto(
                            s,
                            lateral + ((len(texto) * 6 - 1) / 2 - j * 6 - i) * paso,
                            z + (6 - f) * paso,
                        ),
                        ang,
                        0.08,
                        paso + 0.01,
                        paso + 0.01,
                        "Marfil",
                    )


def circuito():
    c = coleccion()
    lotes = defaultdict(Lote)
    pista = Camino(ruta("Ruta_S1")[:-1] + ruta("Ruta_S2")[:-1] + ruta("Ruta_S3"))
    pits = carril_suavizado(c)
    perfiles = json.loads((ROOT / "assets/blender/perfil_monza.json").read_text())
    for s in (1, 2, 3):
        bpy.data.objects[f"Ruta_S{s}"]["avance"] = perfiles[f"s{s}"]
    bpy.data.objects["Ruta_S1"]["lanzamiento"] = perfiles["salida"]
    # La colección original contiene el asfalto y su trayectoria OpenF1, en metros.
    for obj, tono in [
        ("Terreno", "Césped"),
        ("Sector_1", "Asfalto"),
        ("Sector_2", "Asfalto"),
        ("Sector_3", "Asfalto"),
        ("Carril_Pits", "Sombra"),
    ]:
        bpy.data.objects[obj].data.materials[0] = material(tono)
    for o in bpy.data.objects:
        if o.name.startswith("Garaje_"):
            o.data.materials[0] = material("Hormigón")
    lotes["Basamento del parque"].caja((0, 0, -13), 0, 1393.65, 2310.15, 12.0, "Tierra")
    escapes = [
        (0.169, -1, 55, 65),
        (0.205, 1, 30, 60),
        (0.382, -1, 65, 55),
        (0.457, -1, 48, 54),
        (0.520, -1, 45, 67),
        (0.677, 1, 40, 52),
        (0.716, -1, 42, 76),
        (0.887, -1, 115, 95),
    ]

    def distancia_valla(s, lado):
        for f, signo, a, b in escapes:
            d = s - f * pista.total
            if lado == signo and -a - 25 < d < b + 25:
                return 21 + 19 * math.sin(math.pi * (d + a + 25) / (a + b + 50))
        return 21

    arte_monza.cerramientos(c, pista, distancia_valla)

    # Arcenes y guardarraíles con pasos de acceso en el complejo de boxes.
    for lado in (-1, 1):
        pista.tira(
            lotes["Arcenes"],
            0,
            pista.total,
            lado * 6.45,
            lado * 7.45,
            -0.035,
            "Sombra",
            9,
        )
        for s in range(0, int(pista.total) - 8, 8):
            if lado == -1 and (s < 480 or s > pista.total - 310):
                continue
            a = Vector(pista.punto(s, lado * distancia_valla(s, lado)))
            b = Vector(pista.punto(s + 8, lado * distancia_valla(s + 8, lado)))
            delta = b - a
            m = (a + b) / 2
            yaw = math.atan2(delta.y, delta.x)
            rail = lotes["Biondas y postes"]
            rail.caja((a.x, a.y, 0), yaw, 0.25, 0.25, 1.1, "Sombra")
            for z in (0.34, 0.76):
                rail.caja((m.x, m.y, z), yaw, delta.length + 0.03, 0.23, 0.23, "Acero")
            if s % 160 < 104:
                rail.caja((a.x, a.y, 1), yaw, 0.14, 0.14, 2.4, "Acero")
                for z in (1.6, 2.35, 3.2):
                    rail.caja((m.x, m.y, z), yaw, delta.length, 0.05, 0.05, "Acero")
    for j, (fraccion, lado, antes, despues) in enumerate(escapes):
        centro = fraccion * pista.total
        for i in range(30):
            a = centro - antes + (antes + despues) * i / 30
            b = centro - antes + (antes + despues) * (i + 1) / 30
            ancho = 16 + math.sin(math.pi * (i + 0.5) / 30) * 18
            pista.tira(
                lotes["Escapatorias de grava"],
                a,
                b,
                lado * 10.8,
                lado * ancho,
                -0.05,
                "Grava",
            )
            pista.tira(
                lotes["Franjas tricolores"],
                a,
                b,
                lado * 7.6,
                lado * 8.4,
                0.078,
                ["Verde", "Marfil", "Rojo"][i // 3 % 3],
            )
    # Perfil bajo de los pianos. Los bordes inclinados y los nervios captan la luz al pasar.
    for inicio, longitud, lado in (
        (950, 77, -1),
        (1030, 86, 1),
        (2180, 82, 1),
        (2270, 72, -1),
        (2630, 125, -1),
        (2900, 130, -1),
        (3890, 91, 1),
        (3985, 117, -1),
        (4130, 96, 1),
        (5060, 215, -1),
    ):
        for k in range(math.ceil(longitud / 3.2)):
            a = inicio + 3.2 * k
            b = min(a + 3.2, inicio + longitud)
            color = "Pintura blanca" if k % 2 else "Pintura roja"
            for v0, v1, z0, z1 in (
                (6.5, 6.75, 0.064, 0.091),
                (6.75, 7.7, 0.091, 0.17),
                (7.7, 8.1, 0.17, 0.095),
            ):
                vertices = [
                    pista.punto(s, lado * v, z)
                    for s, v, z in ((a, v0, z0), (b, v0, z0), (b, v1, z1), (a, v1, z1))
                ]
                lotes["Pianos estriados"].forma(vertices, [(0, 1, 2, 3)], color)
            p, u, n = pista.marco(a + 0.2)
            ang = math.atan2(u.y, u.x)
            for j in range(3):
                q = p + n * lado * 7.3 + u * (j * 0.22)
                lotes["Pianos estriados"].caja(
                    (*q, 0.147), ang, 0.054, 0.62, 0.027, color
                )
        for distancia in (18, 32, 48, 75):
            # Huellas discontinuas y de anchura variable en las frenadas.
            for lateral in (-0.82, 0.82):
                a = inicio - distancia
                anchura = 0.063 + (distancia % 8) * 0.007
                pista.tira(
                    lotes["Huellas de frenada"],
                    a,
                    a + 10 + distancia * 0.18,
                    lateral - anchura,
                    lateral + anchura,
                    0.054,
                    "Caucho",
                    3,
                )
    # Muro de boxes con paños de hormigón, juntas y borde superior.
    for s in range(-184, 277, 6):
        d = s % pista.total
        p, u, n = pista.marco(d)
        q = p - n * 8.8
        ang = math.atan2(u.y, u.x)
        lotes["Muro de boxes"].caja((*q, 0.02), ang, 5.92, 0.52, 0.99, "Cemento")
        lotes["Muro de boxes"].caja(
            (*q, 1.01), ang, 5.95, 0.65, 0.095, "Pintura blanca"
        )
        if s % 24 == -184 % 24:
            lotes["Muro de boxes"].tubo((*q, 1.08), (*q, 2.18), 0.046, "Acero", 6)
    # Cabinas de estrategia sobre el lado protegido del muro.
    l = lotes["Puestos de estrategia"]
    for i in range(10):
        d = (-134 + 20 * i) % pista.total
        p, u, n = pista.marco(d)
        ang = math.atan2(u.y, u.x)
        for largo in (-2.2, 2.2):
            a = p + u * largo - n * 9.45
            l.tubo((*a, 0.10), (*a, 2.62), 0.053, "Acero galvanizado", 7)
        q = p - n * 10.05
        l.caja((*q, 2.60), ang, 4.85, 1.86, 0.12, "Cubierta")
        a = p - n * 9.60
        l.caja((*a, 0.96), ang, 4.45, 0.70, 0.11, "Grafito")
        for j in (-1.36, -0.45, 0.45, 1.36):
            a = p + u * j - n * 9.49
            l.caja((*a, 1.08), ang, 0.73, 0.14, 0.44, "Carbón")
            a += n * 0.073
            l.caja((*a, 1.105), ang, 0.66, 0.012, 0.365, "Visor")
            a = p + u * j - n * 10.52
            l.caja((*a, 0.52), ang, 0.56, 0.49, 0.12, "Asiento oscuro")
            a -= n * 0.24
            l.caja((*a, 0.61), ang, 0.55, 0.065, 0.36, "Asiento oscuro")
    ocupados = []
    asistentes = []

    def edificio(s, offset, largo, filas, cubierta=True):
        p, u, n = pista.marco(s)
        ang = math.atan2(u.y, u.x)
        signo = 1 if offset > 0 else -1

        def ubic(a, b, z):
            q = p + u * a + n * (offset + b * signo)
            return (q.x, q.y, z)

        lote = lotes["Tribunas y asientos"]
        filas += max(1, filas // 3)
        paso = 0.99
        ocupados.append((Vector(ubic(0, filas * 0.75, 0)[:2]), largo * 0.58 + 8))
        for f in range(filas):
            v = f * 1.27
            z = 0.53 + f * 0.72
            lote.caja(ubic(0, v, 0), ang, largo, 1.32, z, "Hormigón")
            for i in range(int(largo / paso)):
                a = -largo / 2 + paso * (i + 0.55)
                if i % 21 in (0, 1):
                    if i % 21 == 0:
                        lote.caja(
                            ubic(a + 0.41, v - 0.5, z + 0.008),
                            ang,
                            1.78,
                            0.09,
                            0.015,
                            "Pintura blanca",
                        )
                        if f % 3 == 0:
                            lote.tubo(
                                ubic(a - 0.46, v, z),
                                ubic(a - 0.46, v, z + 0.87),
                                0.035,
                                "Acero galvanizado",
                                5,
                            )
                    continue
                asiento = "Asiento" if (i // 21) % 3 else "Asiento oscuro"
                lote.caja(ubic(a, v, z + 0.14), ang, 0.49, 0.48, 0.10, asiento)
                lote.caja(ubic(a, v + 0.22, z + 0.21), ang, 0.47, 0.075, 0.23, asiento)
                if R.random() > 0.73:
                    continue
                a += R.uniform(-0.07, 0.07)
                talla = R.uniform(0.89, 1.13)
                color = R.choices(range(6), weights=(4, 2, 1, 2, 1, 2))[0]
                variante = color + 6 * R.randrange(3)
                asistentes.append(
                    (
                        s,
                        ubic(a, v, z),
                        ang + (math.pi if signo < 0 else 0),
                        variante,
                        talla,
                    )
                )
        # Barandillas, escaleras y cerchas abiertas de la cubierta, con un vuelo sobre la primera fila.
        altura = filas * 0.72 + 3.2
        for offset_v, z0 in ((-0.72, 0.50), ((filas - 1) * 1.27 + 0.65, filas * 0.72)):
            for a in range(0, int(largo), 5):
                lote.tubo(
                    ubic(a - largo / 2, offset_v, z0),
                    ubic(a - largo / 2, offset_v, z0 + 1.01),
                    0.047,
                    "Acero galvanizado",
                    6,
                )
            for dz in (0.55, 1.01):
                lote.tubo(
                    ubic(-largo / 2, offset_v, z0 + dz),
                    ubic(largo / 2, offset_v, z0 + dz),
                    0.044,
                    "Acero galvanizado",
                    6,
                )
        if cubierta:
            fondo = filas * 1.27
            for a0 in range(0, int(largo) + 1, 11):
                a = min(largo / 2 - 0.45, a0 - largo / 2 + 0.45)
                lote.tubo(
                    ubic(a, fondo, 0), ubic(a, fondo, altura + 0.20), 0.17, "Acero", 8
                )
                lote.tubo(
                    ubic(a, fondo, altura - 1.65),
                    ubic(a, -0.68, altura - 0.23),
                    0.12,
                    "Acero",
                    6,
                )
                lote.tubo(
                    ubic(a, fondo, altura + 0.08),
                    ubic(a, -0.68, altura - 0.23),
                    0.115,
                    "Acero",
                    6,
                )
                for j in range(4):
                    v0 = fondo * j / 4
                    v1 = fondo * (j + 1) / 4
                    lote.tubo(
                        ubic(a, v0, altura - 0.23 - 1.35 * j / 4),
                        ubic(a, v1, altura - 0.20 + 0.24 * (j + 1) / 4),
                        0.061,
                        "Acero galvanizado",
                        6,
                    )
            lote.caja(
                ubic(0, (fondo - 0.7) / 2, altura + 0.09),
                ang,
                largo + 2.4,
                fondo + 1.6,
                0.22,
                "Cubierta",
            )
            lote.caja(
                ubic(0, -1.05, altura - 0.10), ang, largo + 2.4, 0.14, 0.36, "Grana"
            )

    for s, off, largo, filas in [
        (44, 31, 110, 7),
        (175, 34, 92, 6),
        (930, 39, 72, 5),
        (1240, -36, 76, 5),
        (2350, 39, 85, 5),
        (3070, 38, 66, 4),
        (3990, -39, 91, 6),
        (5190, 42, 90, 5),
        (pista.total - 110, 30, 82, 6),
    ]:
        edificio(s, off, largo, filas, filas > 5)
    arte_monza.publico(c, Lote, asistentes)
    # Línea de meta, cajones escalonados y pórticos.
    for i in range(20):
        s = pista.total - 7 - i * 7.6
        off = (-1 if i % 2 else 1) * 2.8
        pista.tira(
            lotes["Cajones de salida"],
            s,
            s + 0.22,
            off - 1.3,
            off + 1.3,
            0.091,
            "Marfil",
        )
        for d in (-1.3, 1.3):
            pista.tira(
                lotes["Cajones de salida"],
                s - 2,
                s,
                off + d - 0.08,
                off + d + 0.08,
                0.091,
                "Marfil",
            )
    for i in range(12):
        for j in range(2):
            pista.tira(
                lotes["Bandera a cuadros"],
                j * 0.7,
                (j + 1) * 0.7,
                -6 + i,
                -5 + i,
                0.094,
                "Carbón" if (j + i) % 2 else "Marfil",
            )
    for s in (14, 1680, 3700):
        p, u, n = pista.marco(s)
        ang = math.atan2(u.y, u.x)
        l = lotes["Puentes y semáforo"]
        for lado in (-1, 1):
            l.caja(pista.punto(s, lado * 11), ang, 1.6, 1.8, 7.4, "Hormigón")
        l.caja((*p, 7.2), ang, 2.8, 25, 2.5, "Carbón")
        arte_monza.rotulo(
            c,
            pista,
            s - 1.43,
            0,
            8.05,
            "MONZA" if s == 14 else "AUTODROMO  NAZIONALE",
            1.65 if s == 14 else 0.94,
            material("Marfil"),
        )
        arte_monza.rotulo_fachada(
            c,
            pista.punto(s + 1.46, 0, 8.62),
            (u.x, u.y, 0),
            "MONZA  •  1922" if s == 14 else "AUTODROMO  NAZIONALE",
            1.30 if s == 14 else 0.97,
            material("Marfil"),
        )
        # Pasarela de los técnicos, celosía y escalera de acceso al dorso del tablero.
        l.caja(pista.punto(s + 1.88, 0, 7.03), ang, 1.04, 24.1, 0.13, "Acero")
        for z in (7.61, 8.03):
            l.tubo(
                pista.punto(s + 2.39, -11.95, z),
                pista.punto(s + 2.39, 11.95, z),
                0.041,
                "Acero",
                6,
            )
        for lateral in range(-12, 13, 2):
            l.tubo(
                pista.punto(s + 2.39, lateral, 7.08),
                pista.punto(s + 2.39, lateral, 8.03),
                0.042,
                "Acero",
                6,
            )
            if lateral < 12:
                l.tubo(
                    pista.punto(s + 1.36, lateral, 6.82),
                    pista.punto(s + 1.36, lateral + 2, 7.19),
                    0.053,
                    "Grafito",
                    6,
                )
        for lateral in (10.66, 11.32):
            l.tubo(
                pista.punto(s + 1.04, lateral, 0.2),
                pista.punto(s + 1.04, lateral, 7.24),
                0.047,
                "Acero",
                6,
            )
        for peldaño in range(20):
            z = 0.35 + peldaño * 0.35
            l.tubo(
                pista.punto(s + 1.04, 10.66, z),
                pista.punto(s + 1.04, 11.32, z),
                0.033,
                "Acero",
                6,
            )
        for i, col in enumerate(("Verde", "Marfil", "Rojo")):
            l.caja(pista.punto(s - 1.43, (i - 1) * 5, 7.35), ang, 0.12, 4.9, 0.24, col)
            l.caja(pista.punto(s + 1.44, (i - 1) * 5, 7.72), ang, 0.06, 4.9, 0.15, col)
        if s == 14:
            for i in range(5):
                lateral = i * 0.85 - 1.7
                l.caja(
                    pista.punto(s - 1.5, lateral, 6.185),
                    ang,
                    0.45,
                    0.62,
                    1.0,
                    "Grafito",
                )
                for z in (6.45, 6.92):
                    l.tubo(
                        pista.punto(s - 1.70, lateral, z),
                        pista.punto(s - 1.82, lateral, z),
                        0.227,
                        "Carbón",
                        16,
                    )
                    lotes["Lentes de salida"].tubo(
                        pista.punto(s - 1.823, lateral, z),
                        pista.punto(s - 1.83, lateral, z),
                        0.179,
                        "Lentes de salida",
                        16,
                    )
    # El edificio de boxes sigue la alineación de los garajes del archivo base.
    garajes = sorted(
        [o for o in bpy.data.objects if o.name.startswith("Garaje_")],
        key=lambda o: o.name,
    )
    centros = [
        sum((o.matrix_world @ Vector(v) for v in o.bound_box), Vector()) / 8
        for o in garajes
    ]
    eje = (centros[-1] - centros[0]).normalized()
    decimo = garajes[-1].copy()
    decimo.name = "Garaje_10"
    c.objects.link(decimo)
    delta = centros[-1] - centros[-2]
    decimo.location += delta
    centros.append(centros[-1] + delta)
    equipos = (
        "Red Bull Racing Honda RBPT",
        "Mercedes",
        "Ferrari",
        "McLaren Mercedes",
        "Aston Martin Aramco Mercedes",
        "Alpine Renault",
        "Williams Mercedes",
        "RB Honda RBPT",
        "Kick Sauber Ferrari",
        "Haas Ferrari",
    )
    ang = math.atan2(eje.y, eje.x)
    normal = Vector((-eje.y, eje.x, 0))
    if normal.x > 0:
        normal = -normal
    l = lotes["Paddock y control de carrera"]
    libreas_box = (
        "Azul",
        "Cristal",
        "Rojo",
        "Ocre",
        "Bosque",
        "Azul",
        "Azul",
        "Azul",
        "Brotes",
        "Marfil",
    )
    nombres_box = (
        "RED BULL",
        "MERCEDES",
        "FERRARI",
        "McLAREN",
        "ASTON MARTIN",
        "ALPINE",
        "WILLIAMS",
        "RB",
        "KICK SAUBER",
        "HAAS",
    )
    for i, p in enumerate(centros):
        marca = bpy.data.objects.new(f"Box_{i + 1:02}", None)
        c.objects.link(marca)
        j = min(range(len(pits.p)), key=lambda j: (pits.p[j] - p.xy).length)
        marca.location = (*pits.p[j], 0.12)
        marca["equipo"] = equipos[i]
        arte_monza.box(c, pits, j, equipos[i], i, Lote, lotes, material)
        # Límite pintado del puesto. El orden de garajes es ilustrativo.
        l.caja(
            (marca.location.x, marca.location.y, 0.096), ang, 5.6, 0.14, 0.012, "Ocre"
        )
        for lado in (-1, 0, 1):
            q = p + eje * (lado * 5.3) + normal * 5.93
            l.caja((q.x, q.y, 0.1), ang, 4.9, 0.4, 4.1, "Carbón")
            l.caja(
                (q.x, q.y, 4.3),
                ang,
                5.1,
                0.5,
                0.72,
                libreas_box[i],
            )

            def bahia(du, dv, z):
                a = q + eje * du + normal * dv
                return (a.x, a.y, z)

            for extremo in (-2.39, 2.39):
                l.caja(
                    bahia(extremo, 0.37, 0.13),
                    ang,
                    0.12,
                    0.42,
                    4.04,
                    "Acero galvanizado",
                )
            l.caja(bahia(0, 0.58, 3.96), ang, 4.78, 0.18, 0.081, "Pintura blanca")
            l.caja(bahia(-1.48, 0.45, 0.15), ang, 1.18, 0.46, 0.94, libreas_box[i])
            l.caja(bahia(-1.48, 0.49, 1.09), ang, 1.25, 0.48, 0.08, "Acero")
            for cajon in range(4):
                l.caja(
                    bahia(-1.48, 0.69, 0.30 + cajon * 0.17),
                    ang,
                    0.86,
                    0.032,
                    0.030,
                    "Grafito",
                )
            l.caja(bahia(1.43, 0.30, 1.21), ang, 0.90, 0.16, 0.59, "Grafito")
            l.caja(bahia(1.43, 0.396, 1.26), ang, 0.78, 0.03, 0.48, "Visor")
            for tubo in (2.95, 3.26):
                l.caja(bahia(0, 0.26, tubo), ang, 4.35, 0.08, 0.035, "Acero")
        emplazamiento = p + normal * 6.28
        arte_monza.rotulo_fachada(
            c,
            (emplazamiento.x, emplazamiento.y, 4.66),
            normal,
            nombres_box[i],
            0.63,
            material("Carbón" if i == 9 else "Marfil"),
        )
        l.caja((p.x, p.y, 7), ang, 19.4, 13, 2.1, "Cristal")
        l.caja((p.x, p.y, 9.1), ang, 19.7, 14, 0.6, "Marfil")
    p = centros[-1] + eje * 24
    for f in range(4):
        l.caja((p.x, p.y, f * 4), ang, 15, 14, 3.2, "Cristal")
        l.caja((p.x, p.y, f * 4 + 3.1), ang, 16, 15, 0.9, "Marfil")
    for i in range(15):
        p = centros[0] + eje * (i * 12) - normal * (23 + (i % 2) * 12)
        l.caja(
            (p.x, p.y, 0.8),
            ang + math.pi / 2,
            12,
            2.9,
            3.6,
            ("Marfil", "Rojo", "Azul", "Carbón")[i % 4],
        )
        q = p - normal * 7.6
        l.caja((q.x, q.y, 0.55), ang + math.pi / 2, 2.8, 2.7, 2.8, "Marfil")
        l.caja((q.x, q.y, 2.6), ang + math.pi / 2, 2.82, 2.73, 0.5, "Cristal")
    for s in (240, 870, 1420, 2020, 2570, 3280, 3940, 4700, 5380):
        p, u, n = pista.marco(s)
        p += n * 26
        ang = math.atan2(u.y, u.x)
        l = lotes["Puestos de comisarios"]
        l.caja((*p, 0), ang, 3.5, 2.5, 1.3, "Marfil")
        l.caja((*p, 1.3), ang, 3.4, 2.4, 1.15, "Cristal")
        l.caja((*p, 2.45), ang, 4, 3, 0.25, "Rojo")
        # Panel orientado hacia el piloto que se aproxima al puesto.
        l.tubo(pista.punto(s, 16, 0), pista.punto(s, 16, 3.20), 0.105, "Acero", 8)
        l.caja(pista.punto(s, 16, 2.61), ang, 0.24, 1.55, 0.99, "Grafito")
        l.caja(pista.punto(s - 0.148, 16, 2.67), ang, 0.057, 1.43, 0.86, "Carbón")
        lotes["Paneles de bandera"].caja(
            pista.punto(s - 0.186, 16, 2.71),
            ang,
            0.014,
            1.33,
            0.78,
            "Matriz de banderas",
        )
        for shift in (-2.8, 2.8):
            q = p + u * shift
            l.caja((*q, 0), ang, 0.49, 0.43, 1.26, "Ocre")
            l.caja((*q, 1.26), ang, 0.33, 0.33, 0.33, "Marfil")
    arte_monza.bosque_fotografico(c, pista, pits, ocupados)
    arte_monza.suelo_nativo(c)
    for giro, lado in [(980, 1), (2190, -1), (2730, -1), (3960, 1), (5190, -1)]:
        for distancia in (150, 100, 50):
            s = giro - distancia
            offset = lado * 13
            _, u, _ = pista.marco(s)
            ang = math.atan2(u.y, u.x)
            l = lotes["Carteles de frenada"]
            l.caja(pista.punto(s, offset, 0), ang, 0.12, 0.16, 1.3, "Acero")
            l.caja(pista.punto(s, offset, 1.2), ang, 0.18, 1.8, 0.93, "Carbón")
            letras(l, pista, s - 0.14, str(distancia), 1.31, offset, 0.095)
    for j, (x, y, z, color) in enumerate(
        [(-310, 860, 112, "Ocre"), (320, 935, 165, "Rojo"), (530, -690, 132, "Azul")]
    ):
        # Decoración del diorama en los claros del parque.
        l = lotes["Globos sobre el parque"]
        lados = 14
        niveles = [(2.3, 5), (5.7, 9), (9, 16), (8.5, 21), (5.2, 24), (0.5, 25.5)]
        for (r1, h1), (r2, h2) in zip(niveles, niveles[1:]):
            for k in range(lados):
                a = k * TAU / lados
                b = (k + 1) * TAU / lados
                l.forma(
                    [
                        (x + r * math.cos(t), y + r * math.sin(t), z + h)
                        for r, h, t in [
                            (r1, h1, a),
                            (r1, h1, b),
                            (r2, h2, b),
                            (r2, h2, a),
                        ]
                    ],
                    [(0, 1, 2, 3)],
                    color if k % 4 else "Marfil",
                )
        l.caja((x, y, z), 0, 2.3, 1.8, 1.6, "Tierra")
        for dx in (-0.9, 0.9):
            for dy in (-0.65, 0.65):
                l.caja((x + dx, y + dy, z + 1.6), 0, 0.1, 0.1, 3.6, "Carbón")
    arte_monza.parque(c, pista, lotes, material)
    for nombre, l in lotes.items():
        pieza = l.objeto(nombre, c)
        if nombre == "Lentes de salida":
            pieza["senal_luminosa"] = "salida"
        if nombre == "Paneles de bandera":
            pieza["senal_luminosa"] = "amarilla"
    arte_monza.maqueta(c, pista, pits, Lote, material, COLORES)
    arte_monza.superficies(material)
    arte_monza.superficies_escaneadas(material)
    bpy.data.objects["Paneles de bandera"].hide_render = True
    guias = []
    for o in bpy.context.scene.objects:
        if o.name.startswith(("Ruta_", "Box_")) or o.name == "Servicio_Pits":
            datos = {
                k: list(v) if hasattr(v, "to_list") else v
                for k, v in o.items()
                if k in ("puntos_gltf", "avance", "lanzamiento", "equipo")
            }
            guias.append(
                dict(
                    nombre=o.name,
                    datos=datos,
                    pos=[o.location.x, o.location.z, -o.location.y],
                )
            )
    (OUT / "guias_monza.json").write_text(
        json.dumps(guias, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    bpy.context.scene["referencia_visual"] = (
        "Trazada OpenF1 9590. Ortofoto © AGEA 2024, CC BY 4.0. Edificios, alturas y escuderías interpretados por PitWall."
    )
    guardar("monza_2024")


def coche():
    # Una escena propia mantiene el archivo abierto del circuito intacto.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = coleccion()
    piezas = defaultdict(Lote)

    def suavizar(seccion, cerrada=False):
        """Recorte de esquinas de Chaikin, conservando los extremos longitudinales."""
        vertices = [np.asarray(v) for v in seccion]
        salida = [] if cerrada else [vertices[0]]
        for a, b in zip(vertices, vertices[1:] + ([vertices[0]] if cerrada else [])):
            salida.extend((a * 0.75 + b * 0.25, a * 0.25 + b * 0.75))
        if not cerrada:
            salida.append(vertices[-1])
        return salida

    def perfil(nombre, estaciones, mat):
        rings = []
        contorno = [
            (-0.72, 0),
            (0.72, 0),
            (1, 0.22),
            (0.93, 0.69),
            (0.53, 1),
            (-0.53, 1),
            (-0.93, 0.69),
            (-1, 0.22),
        ]
        if nombre != "Suelo y difusor":
            contorno = suavizar(suavizar(contorno, True), True)
            estaciones = suavizar(estaciones)
        for y, w, suelo, h in estaciones:
            rings.append([(w * x, y, suelo + h * z) for x, z in contorno])
        # El contorno está en XZ y el avance en +Y.
        piezas[nombre].anillos([list(reversed(r)) for r in rings], mat)

    def barra(nombre, a, b, r, mat):
        a, b = Vector(a), Vector(b)
        u = (b - a).normalized()
        v = u.cross(
            Vector((0, 0, 1)) if abs(u.z) < 0.9 else Vector((0, 1, 0))
        ).normalized()
        w = u.cross(v)
        piezas[nombre].anillos(
            [
                [
                    p + r * (v * math.cos(i * TAU / 8) + w * math.sin(i * TAU / 8))
                    for i in range(8)
                ]
                for p in (a, b)
            ],
            mat,
        )

    perfil(
        "Suelo y difusor",
        [
            (-2.20, 0.85, 0.12, 0.26),
            (-1.7, 0.94, 0.10, 0.12),
            (0.92, 0.88, 0.10, 0.09),
            (1.4, 0.36, 0.13, 0.13),
        ],
        "Carbón",
    )
    perfil(
        "Monocasco",
        [
            (-2.13, 0.23, 0.24, 0.34),
            (-1.48, 0.47, 0.23, 0.64),
            (-0.76, 0.64, 0.22, 0.69),
            (0.38, 0.50, 0.22, 0.52),
            (1.14, 0.34, 0.25, 0.40),
            (2.1, 0.18, 0.29, 0.24),
            (2.48, 0.14, 0.27, 0.14),
        ],
        "Carrocería",
    )
    for lado in (-1, 1):
        for nombre in ("Pontones", "Admisiones"):
            # Laterales socavados en la entrada y estrechamiento hacia la caja de cambios.
            forma = [
                (-1.69, 0.35, 0.15, 0.23, 0.25),
                (-1.34, 0.43, 0.24, 0.23, 0.33),
                (-0.81, 0.48, 0.315, 0.225, 0.45),
                (-0.34, 0.49, 0.335, 0.25, 0.49),
                (0.12, 0.49, 0.34, 0.31, 0.465),
                (0.33, 0.49, 0.30, 0.365, 0.362),
                (0.43, 0.48, 0.27, 0.42, 0.266),
            ]
            if nombre == "Admisiones":
                forma = [
                    (0.432, 0.48, 0.224, 0.451, 0.164),
                    (0.441, 0.48, 0.219, 0.455, 0.159),
                ]
            contorno = suavizar(
                [
                    (-0.76, 0),
                    (0.50, 0),
                    (0.79, 0.15),
                    (0.96, 0.43),
                    (1, 0.70),
                    (0.85, 0.94),
                    (0.53, 1),
                    (0.20, 0.91),
                    (-0.29, 0.85),
                    (-0.83, 1),
                    (-1, 0.55),
                ],
                True,
            )
            rings = [
                [(lado * (centro + x * w), y, z + dz * h) for x, dz in contorno]
                for y, centro, w, z, h in suavizar(forma)
            ]
            piezas[nombre].anillos(
                [list(reversed(r)) for r in rings] if lado > 0 else rings,
                "Carrocería" if nombre == "Pontones" else "Carbón",
            )
            if nombre == "Pontones":
                for i in range(len(rings) - 1):
                    a = rings[i]
                    b = rings[i + 1]
                    # Cinta de pintura que abraza el hombro abombado del pontón.
                    arista = lambda ring, j, k: tuple(
                        np.asarray(ring[j]) * (1 - k)
                        + np.asarray(ring[j + 1]) * k
                        + np.array([lado * 0.0018, 0, 0.001])
                    )
                    tira = [
                        arista(a, 8, 0.18),
                        arista(b, 8, 0.18),
                        arista(b, 8, 0.65),
                        arista(a, 8, 0.65),
                    ]
                    piezas["Filete de librea"].forma(tira, [(0, 1, 2, 3)], "Acento")
                    panza = [
                        arista(a, 4, 0.1),
                        arista(b, 4, 0.1),
                        arista(b, 4, 0.75),
                        arista(a, 4, 0.75),
                    ]
                    piezas["Filete de librea"].forma(panza, [(0, 1, 2, 3)], "Grafito")
        for y in (-1.63, 1.53):
            nombre = ("Trasera" if y < 0 else "Delantera") + (
                " izquierda" if lado < 0 else " derecha"
            )

            def llanta(radios, mat):
                rings = [
                    [
                        (
                            lado * (0.80 + dx),
                            y + r * math.cos(i * TAU / 40),
                            0.365 + r * math.sin(i * TAU / 40),
                        )
                        for i in range(40)
                    ]
                    for dx, r in radios
                ]
                piezas[nombre].anillos(
                    rings if lado > 0 else list(reversed(rings)), mat
                )

            w = 0.195 if y < 0 else 0.16
            llanta(
                [
                    (-w, 0.29),
                    (-w + 0.025, 0.35),
                    (0, 0.365),
                    (w - 0.025, 0.355),
                    (w, 0.31),
                ],
                "Neumático",
            )
            llanta([(w, 0.233), (w + 0.008, 0.226)], "Llanta")
            # Tapacubos cóncavo, anillos torneados y ranuras radiales de refrigeración.
            llanta(
                [(w + 0.009, 0.229), (w + 0.013, 0.211), (w + 0.014, 0.184)], "Grafito"
            )
            llanta([(w + 0.015, 0.132), (w + 0.018, 0.119)], "Titanio")
            llanta(
                [(w + 0.020, 0.065), (w + 0.034, 0.053), (w + 0.035, 0.033)], "Titanio"
            )
            for k in range(10):
                a = k * TAU / 10
                x = lado * (0.822 + w)
                verts = [
                    (x, y + r * math.cos(a + t), 0.365 + r * math.sin(a + t))
                    for r, t in (
                        (0.15, 0),
                        (0.208, 0.10),
                        (0.208, 0.18),
                        (0.151, 0.066),
                    )
                ]
                piezas[nombre].forma(verts, [(0, 1, 2, 3)], "Carbón")
            # Aro de compuesto y tuerca central en la cara exterior.
            vs = [
                (
                    lado * (0.809 + w),
                    y + r * math.cos(i * TAU / 32),
                    0.365 + r * math.sin(i * TAU / 32),
                )
                for i in range(32)
                for r in (0.279, 0.295)
            ]
            piezas[nombre].forma(
                vs,
                [(i, (i + 2) % 64, (i + 3) % 64, i + 1) for i in range(0, 64, 2)],
                "Goma",
            )
            llanta([(w + 0.009, 0.075), (w + 0.025, 0.062)], "Ocre")
            for j in range(9):
                a = j * TAU / 9
                x = lado * (0.812 + w)
                barra(
                    nombre,
                    (x, y + 0.085 * math.cos(a), 0.365 + 0.085 * math.sin(a)),
                    (
                        x,
                        y + 0.19 * math.cos(a + 0.18),
                        0.365 + 0.19 * math.sin(a + 0.18),
                    ),
                    0.013,
                    "Acero",
                )
            for dy in (-0.45, 0.39):
                barra(
                    "Suspensión",
                    (lado * 0.33, y + dy, 0.33),
                    (lado * 0.76, y, 0.30),
                    0.032,
                    "Carbón",
                )
                barra(
                    "Suspensión",
                    (lado * 0.30, y + dy, 0.56),
                    (lado * 0.76, y, 0.40),
                    0.024,
                    "Carbón",
                )
        barra(
            "Halo",
            (lado * 0.39, -0.52, 0.68),
            (lado * 0.35, -0.23, 0.94),
            0.047,
            "Carbón",
        )
        barra(
            "Halo",
            (lado * 0.35, -0.23, 0.94),
            (lado * 0.25, 0.13, 0.94),
            0.047,
            "Carbón",
        )
        barra("Halo", (lado * 0.25, 0.13, 0.94), (0, 0.29, 0.87), 0.043, "Carbón")
        barra(
            "Retrovisores",
            (lado * 0.4, 0.38, 0.65),
            (lado * 0.66, 0.25, 0.76),
            0.017,
            "Carbón",
        )
        piezas["Retrovisores"].caja(
            (lado * 0.68, 0.24, 0.74), 0, 0.15, 0.10, 0.07, "Acento"
        )
    perfil(
        "Habitáculo",
        [(-0.63, 0.20, 0.72, 0.19), (-0.3, 0.33, 0.72, 0.15), (0.22, 0.24, 0.70, 0.11)],
        "Carbón",
    )
    perfil(
        "Casco del piloto",
        [
            (-0.40, 0.12, 0.79, 0.18),
            (-0.34, 0.164, 0.78, 0.29),
            (-0.15, 0.16, 0.79, 0.25),
            (-0.10, 0.11, 0.79, 0.16),
        ],
        "Casco",
    )
    perfil(
        "Visera", [(-0.19, 0.153, 0.89, 0.075), (-0.098, 0.126, 0.89, 0.06)], "Visor"
    )
    barra("Halo", (0, 0.29, 0.87), (0, 0.39, 0.67), 0.036, "Carbón")
    # Columna, volante, pantalla y manos ocupan su posición entre el casco y el pilar del halo.
    barra("Suspensión", (0, 0.41, 0.69), (0, 0.163, 0.815), 0.021, "Carbón")
    volante = piezas["Volante y guantes"]
    marco = [
        (-0.124, 0.16, 0.865),
        (-0.164, 0.15, 0.847),
        (-0.168, 0.14, 0.778),
        (-0.122, 0.132, 0.756),
        (0.122, 0.132, 0.756),
        (0.168, 0.14, 0.778),
        (0.164, 0.15, 0.847),
        (0.124, 0.16, 0.865),
    ]
    for a, b in zip(marco, marco[1:] + marco[:1]):
        volante.tubo(a, b, 0.016, "Carbón", 10)
    volante.caja((0, 0.154, 0.783), 0, 0.202, 0.037, 0.067, "Grafito")
    volante.caja((0, 0.133, 0.798), 0, 0.104, 0.010, 0.041, "Visor")
    for j in range(9):
        volante.esferoide(
            ((j - 4) * 0.012, 0.127, 0.845),
            (0.004, 0.004, 0.004),
            "Brotes" if j < 4 else "Ocre" if j < 7 else "Rojo",
        )
    for s in (-1, 1):
        for k, color in enumerate(("Rojo", "Azul", "Ocre")):
            volante.esferoide(
                (s * 0.083, 0.132, 0.826 - k * 0.013), (0.005, 0.004, 0.005), color
            )
        volante.esferoide((s * 0.152, 0.146, 0.806), (0.033, 0.032, 0.044), "Marfil")
        volante.tubo(
            (s * 0.165, 0.115, 0.795),
            (s * 0.181, 0.062, 0.781),
            0.028,
            "Carrocería",
            10,
        )
    perfil(
        "Cubierta del motor",
        [
            (-1.91, 0.10, 0.45, 0.23),
            (-1.34, 0.25, 0.53, 0.30),
            (-0.69, 0.21, 0.57, 0.53),
            (-0.52, 0.14, 0.72, 0.47),
        ],
        "Carrocería",
    )
    perfil(
        "Toma superior",
        [(-0.523, 0.104, 0.99, 0.14), (-0.507, 0.104, 0.99, 0.14)],
        "Carbón",
    )

    def perfil_ala(nombre, alas, material_ala):
        # Perfil aerodinámico con borde de ataque redondeado y borde de fuga fino.
        secciones = []
        for x, y, z, cuerda, espesor in alas:
            secciones.append(
                [
                    (x, y + l * cuerda, z + h * espesor)
                    for l, h in (
                        (0.47, -0.12),
                        (0.50, 0.17),
                        (0.43, 0.43),
                        (0.22, 0.59),
                        (-0.16, 0.47),
                        (-0.53, 0.11),
                        (-0.54, -0.05),
                        (-0.12, -0.25),
                        (0.29, -0.37),
                    )
                ]
            )
        piezas[nombre].anillos(secciones, material_ala)

    for i in range(4):
        ala = []
        for t in (-1, -0.80, -0.53, -0.28, 0, 0.28, 0.53, 0.80, 1):
            a = abs(t)
            x = t * (0.96 - 0.025 * i)
            ala.append(
                (
                    x,
                    2.47 - i * 0.12 - 0.13 * a * a,
                    0.116 + i * 0.049 + 0.095 * a**2,
                    (0.21 - 0.019 * i) * (0.86 + 0.25 * math.sin(math.pi * a)),
                    0.053,
                )
            )
        perfil_ala("Ala delantera", ala, "Acento" if i == 3 else "Carbón")
    for lado in (-1, 1):
        endplate = piezas["Ala delantera"]
        for v in (0, 1):
            x = lado * (0.94 + v * 0.027)
            endplate.forma(
                [
                    (x, 2.55, 0.10),
                    (x, 2.42, 0.25),
                    (x, 2.08, 0.35),
                    (x, 1.96, 0.27),
                    (x, 2.02, 0.125),
                ],
                [(0, 1, 2, 3, 4)],
                "Carrocería",
            )
        barra(
            "Ala trasera",
            (lado * 0.12, -1.90, 0.39),
            (lado * 0.19, -2.16, 0.83),
            0.037,
            "Carbón",
        )
        x = lado * 0.535
        piezas["Ala trasera"].forma(
            [
                (x, -2.31, 0.55),
                (x, -2.41, 0.83),
                (x, -2.34, 0.95),
                (x, -2.07, 0.94),
                (x, -1.87, 0.74),
                (x, -1.92, 0.52),
            ],
            [(0, 1, 2, 3, 4, 5)],
            "Carrocería",
        )
    for i in range(2):
        ala = []
        for t in (-1, -0.88, -0.66, -0.35, 0, 0.35, 0.66, 0.88, 1):
            a = abs(t)
            ala.append(
                (
                    t * 0.54,
                    -2.04 - i * 0.205 + 0.040 * a * a,
                    0.756 + i * 0.107 + 0.089 * a**4,
                    (0.26 if i == 0 else 0.20) * (1 - 0.20 * a),
                    0.079,
                )
            )
        perfil_ala("Ala trasera", ala, "Carbón" if i == 0 else "Acento")
    piezas["Actuador DRS"].caja((0, -2.093, 0.792), 0, 0.073, 0.29, 0.085, "Grafito")
    barra("Actuador DRS", (0, -2.13, 0.84), (0, -2.28, 0.91), 0.021, "Titanio")
    piezas["Aleta dorsal"].forma(
        [
            (-0.017, -0.60, 1.12),
            (-0.017, -1.21, 0.91),
            (-0.017, -1.85, 0.63),
            (-0.017, -1.77, 0.77),
            (-0.017, -0.98, 1.11),
        ],
        [(0, 1, 2, 3, 4)],
        "Carrocería",
    )
    piezas["Aleta dorsal"].forma(
        [
            (0.017, -0.60, 1.12),
            (0.017, -1.21, 0.91),
            (0.017, -1.85, 0.63),
            (0.017, -1.77, 0.77),
            (0.017, -0.98, 1.11),
        ],
        [(4, 3, 2, 1, 0)],
        "Carrocería",
    )
    for i in range(-3, 4):
        piezas["Suelo y difusor"].caja(
            (i * 0.19, -1.98, 0.10), 0, 0.033, 0.48, 0.175, "Carbón"
        )
    piezas["Franja de nariz"].forma(
        [
            (-0.043, 1.25, 0.638),
            (0.043, 1.25, 0.638),
            (0.024, 2.06, 0.535),
            (-0.024, 2.06, 0.535),
        ],
        [(0, 3, 2, 1)],
        "Acento",
    )
    for lado in (-1, 1):
        piezas["Franja de pontón"].forma(
            [
                (lado * 0.727, -0.86, 0.666),
                (lado * 0.756, -0.76, 0.672),
                (lado * 0.798, 0.09, 0.716),
                (lado * 0.765, 0.14, 0.731),
            ],
            [(0, 1, 2, 3)],
            "Acento",
        )
    # Escape central, luz trasera, aletas de suelo, cámara T y franjas de casco.
    barra("Escape", (0, -1.86, 0.55), (0, -2.24, 0.57), 0.085, "Acero")
    barra("Escape", (0, -2.232, 0.57), (0, -2.249, 0.57), 0.061, "Carbón")
    piezas["Luz trasera"].caja((0, -2.23, 0.26), 0, 0.21, 0.09, 0.16, "Carbón")
    for a in (-0.063, 0, 0.063):
        for z in (0.29, 0.35):
            piezas["Luz trasera"].caja((a, -2.285, z), 0, 0.043, 0.015, 0.041, "Rojo")
    for lado in (-1, 1):
        for j in range(3):
            piezas["Bordes del suelo"].caja(
                (lado * (0.83 + j * 0.022), -0.38 - j * 0.16, 0.15),
                lado * 0.17,
                0.038,
                0.62,
                0.095,
                "Carbón",
            )
        barra("Cámara T", (0, -0.61, 1.14), (lado * 0.195, -0.61, 1.14), 0.042, "Ocre")
        piezas["Lamas del pontón"].caja(
            (lado * 0.60, -0.48, 0.70), lado * 0.1, 0.12, 0.51, 0.018, "Carbón"
        )
        for j in range(5):
            piezas["Lamas del pontón"].caja(
                (lado * 0.60, -0.69 + j * 0.095, 0.718),
                lado * 0.2,
                0.13,
                0.017,
                0.016,
                "Acero",
            )
    # Lengüetas del difusor, ranuras de refrigeración y costuras del monocasco.
    for lado in (-1, 1):
        for j in range(4):
            piezas["Bordes del suelo"].forma(
                [
                    (lado * 0.86, -0.22 - j * 0.19, 0.095),
                    (lado * 0.99, -0.33 - j * 0.19, 0.10),
                    (lado * 0.97, -0.52 - j * 0.19, 0.21),
                    (lado * 0.875, -0.48 - j * 0.19, 0.138),
                ],
                [(0, 1, 2, 3)],
                "Grafito",
            )
        for j in range(8):
            y = -0.42 - j * 0.11
            piezas["Lamas del pontón"].forma(
                [
                    (lado * 0.48, y, 0.744),
                    (lado * 0.62, y - 0.041, 0.721),
                    (lado * 0.62, y - 0.062, 0.72),
                    (lado * 0.48, y - 0.025, 0.743),
                ],
                [(0, 1, 2, 3)],
                "Carbón",
            )
        for y in (0.48, 0.69, 0.9):
            piezas["Suspensión"].tubo(
                (lado * 0.31, y, 0.432),
                (lado * 0.318, y + 0.048, 0.432),
                0.014,
                "Titanio",
                7,
            )
        piezas["Luz trasera"].caja(
            (lado * 0.53, -2.255, 0.675), 0, 0.040, 0.026, 0.181, "Rojo"
        )
    piezas["Casco del piloto"].forma(
        [
            (-0.13, -0.31, 1.007),
            (-0.122, -0.23, 1.022),
            (0.122, -0.23, 1.022),
            (0.129, -0.31, 1.007),
        ],
        [(0, 1, 2, 3)],
        "Acento",
    )
    for nombre, l in piezas.items():
        obj = l.objeto(nombre, c)
        if nombre.startswith(("Delantera", "Trasera")):
            for f in obj.data.polygons:
                if obj.data.materials[f.material_index].name.endswith("Neumático"):
                    f.use_smooth = True
        elif nombre in (
            "Monocasco",
            "Pontones",
            "Cubierta del motor",
            "Ala trasera",
            "Ala delantera",
            "Casco del piloto",
            "Visera",
            "Toma superior",
            "Admisiones",
        ):
            for cara in obj.data.polygons:
                cara.use_smooth = len(cara.vertices) <= 4
            mod = obj.modifiers.new("Cantos de carrocería", "BEVEL")
            mod.width = 0.009 if nombre.startswith("Ala") else 0.007
            mod.segments = 2
            bpy.context.view_layer.objects.active = obj
            for nombre_mod in [mod.name for mod in obj.modifiers]:
                bpy.ops.object.modifier_apply(modifier=nombre_mod)
    arte_monza.fibra_coche(c, material)
    bpy.context.scene["frente_gltf"] = "-Z"
    guardar("monoplaza")


if __name__ == "__main__":
    if "--" in sys.argv and "coche" in sys.argv[sys.argv.index("--") + 1 :]:
        coche()
    else:
        circuito()
