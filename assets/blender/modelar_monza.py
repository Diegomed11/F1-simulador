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
from mathutils import Vector, kdtree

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
    "Neumático": "25272c",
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

    def esferoide(self, p, radios, color):
        x, y, z = p
        rx, ry, rz = radios
        self.anillos(
            [
                [
                    (
                        x + rx * math.cos(a) * math.cos(i * TAU / 10),
                        y + ry * math.cos(a) * math.sin(i * TAU / 10),
                        z + rz * math.sin(a),
                    )
                    for i in range(10)
                ]
                for a in (-1.53, -0.76, 0, 0.76, 1.53)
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
    camara.location = (5.8, 7.3, 3.6) if es_coche else (2370, -1500, 2130)
    camara.rotation_euler = (-camara.location).to_track_quat("-Z", "Y").to_euler()
    cam.type = "ORTHO"
    cam.ortho_scale = 6.8 if es_coche else 3010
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
    scene.view_settings.exposure = 0.45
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
        for o in bpy.data.collections[GRUPO].objects:
            if o.get("solo_panorama"):
                o.hide_render = False
                o.hide_set(False)
        arte_monza.optimizar_exportacion(bpy.data.collections[GRUPO])
    with tempfile.TemporaryDirectory(dir=OUT.parent) as carpeta:
        modelo = Path(carpeta) / (nombre + ".glb")
        bpy.ops.export_scene.gltf(
            filepath=str(modelo),
            export_format="GLB",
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
    for lado in (-1, 1):
        for j in range(3):
            pista.tira(
                lotes["Franjas de siega"],
                0,
                pista.total,
                lado * (11 + j * 4),
                lado * (13 + j * 4),
                -0.091,
                "Siega",
                12,
            )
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

    # Arcenes y guardarraíles con pasos de acceso en el complejo de boxes.
    for lado in (-1, 1):
        pista.tira(
            lotes["Arcenes"],
            0,
            pista.total,
            lado * 6.4,
            lado * 10.7,
            -0.035,
            "Verde",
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
    ocupados = []

    def edificio(s, offset, largo, filas, cubierta=True):
        p, u, n = pista.marco(s)
        ang = math.atan2(u.y, u.x)
        signo = 1 if offset > 0 else -1

        def ubic(a, b, z):
            q = p + u * a + n * (offset + b * signo)
            return (q.x, q.y, z)

        lote = lotes["Tribunas y asientos"]
        paleta = ["Rojo", "Marfil", "Azul", "Ocre", "Carbón"]
        ocupados.append((Vector(ubic(0, filas * 1.1, 0)[:2]), largo * 0.6 + 10))
        for f in range(filas):
            z = 0.7 + f * 0.97
            lote.caja(ubic(0, f * 1.7, 0), ang, largo, 1.75, z, "Hormigón")
            for i in range(int(largo // 2)):
                if i % 12 in (0, 1):
                    continue
                a = -largo / 2 + 2 * i + 1
                lote.caja(
                    ubic(a, f * 1.7, z),
                    ang,
                    1.25,
                    0.8,
                    0.42,
                    paleta[(f // 2 + i // 9) % 3],
                )
                if R.random() < 0.68:
                    lote.caja(
                        ubic(a, f * 1.7, z + 0.42),
                        ang,
                        0.53,
                        0.46,
                        0.56,
                        R.choice(paleta),
                    )
                    lote.caja(
                        ubic(a, f * 1.7, z + 0.98), ang, 0.33, 0.31, 0.31, "Grava"
                    )
        if cubierta:
            h = filas * 0.97 + 4
            for a in range(0, int(largo), 14):
                lote.caja(
                    ubic(a - largo / 2 + 1, filas * 1.7, 0), ang, 0.65, 0.7, h, "Carbón"
                )
            lote.caja(
                ubic(0, filas * 0.8, h), ang, largo + 3, filas * 1.9, 0.65, "Marfil"
            )
            lote.caja(ubic(0, -1, h - 0.5), ang, largo + 3, 0.7, 0.8, "Rojo")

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
        for i, col in enumerate(("Verde", "Marfil", "Rojo")):
            l.caja(pista.punto(s - 1.43, (i - 1) * 5, 7.35), ang, 0.12, 4.9, 0.24, col)
        if s == 14:
            for i in range(5):
                l.caja(
                    pista.punto(s - 1.5, i * 0.85 - 1.7, 6.45),
                    ang,
                    0.45,
                    0.62,
                    0.61,
                    "Rojo",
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
                ("Rojo", "Ocre", "Azul", "Verde")[i % 4],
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
        for shift in (-2.8, 2.8):
            q = p + u * shift
            l.caja((*q, 0), ang, 0.49, 0.43, 1.26, "Ocre")
            l.caja((*q, 1.26), ang, 0.33, 0.33, 0.33, "Marfil")
    # Parque arbolado, con claros para la pista, el carril, los edificios y las tribunas.
    vx = [pista.punto(i, 0) for i in range(0, int(pista.total), 6)] + [
        pits.punto(i, 0) for i in range(0, int(pits.total), 6)
    ]
    arbolado = kdtree.KDTree(len(vx))
    for i, p in enumerate(vx):
        arbolado.insert(p, i)
    arbolado.balance()
    for k in range(270):
        x0 = R.uniform(-660, 660)
        y0 = R.uniform(-1110, 1110)
        for _ in range(R.randrange(9, 24)):
            x = x0 + R.gauss(0, 32)
            y = y0 + R.gauss(0, 41)
            if abs(x) > 683 or abs(y) > 1140 or arbolado.find((x, y, 0))[2] < 39:
                continue
            if x < -495 and -690 < y < -330:
                continue
            if any((Vector((x, y)) - p).length < rad for p, rad in ocupados):
                continue
            l = lotes["Arboleda del parque"]
            h = R.uniform(8, 19)
            r = h * R.uniform(0.23, 0.39)
            if arbolado.find((x, y, 0))[2] > 53:
                lotes["Sombras del arbolado"].forma(
                    [
                        (
                            x + 2 + r * 1.17 * math.cos(j * TAU / 9),
                            y - 1 + r * 0.85 * math.sin(j * TAU / 9),
                            -0.10,
                        )
                        for j in range(9)
                    ],
                    [tuple(range(9))],
                    "Musgo",
                )
            l.caja((x, y, 0), R.random() * TAU, h * 0.07, h * 0.07, h * 0.55, "Tronco")
            col = R.choice(("Hojas", "Brotes", "Musgo", "Bosque", "Pino"))
            if k % 4 == 0:
                for j in range(2):
                    l.copa(
                        x,
                        y,
                        h * (0.25 + j * 0.23),
                        r * (1 - j * 0.28),
                        h * 0.55,
                        col,
                        [(0, 1, 0), (0.75, 0.43, 0.1), (1, 0.05, 0)],
                    )
            else:
                l.copa(
                    x,
                    y,
                    h * 0.32,
                    r,
                    h * 0.7,
                    col,
                    [(0, 0.45, 0), (0.30, 1, 0.2), (0.72, 0.85, -0.12), (1, 0.18, 0.1)],
                )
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
        l.objeto(nombre, c)
    arte_monza.maqueta(c, pista, pits, Lote, material, COLORES)
    arte_monza.superficies(material)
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
        "Diorama original de Monza; trazado OpenF1 9590. Paisajismo ilustrativo."
    )
    guardar("monza_2024")


def coche():
    # Una escena propia mantiene el archivo abierto del circuito intacto.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = coleccion()
    piezas = defaultdict(Lote)

    def perfil(nombre, estaciones, mat):
        rings = []
        for y, w, suelo, h in estaciones:
            rings.append(
                [
                    (w * x, y, suelo + h * z)
                    for x, z in [
                        (-0.72, 0),
                        (0.72, 0),
                        (1, 0.22),
                        (0.91, 0.72),
                        (0.52, 1),
                        (-0.52, 1),
                        (-0.91, 0.72),
                        (-1, 0.22),
                    ]
                ]
            )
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
            forma = [
                (-1.55, 0.17, 0.22, 0.28),
                (-0.9, 0.31, 0.23, 0.47),
                (0.16, 0.34, 0.27, 0.49),
                (0.43, 0.27, 0.38, 0.28),
            ]
            if nombre == "Admisiones":
                forma = [(0.432, 0.23, 0.42, 0.17), (0.442, 0.22, 0.42, 0.16)]
            rings = [
                [
                    (lado * 0.48 + x * w, y, z + dz * h)
                    for x, dz in [
                        (-0.8, 0),
                        (0.8, 0),
                        (1, 0.45),
                        (0.78, 1),
                        (-0.78, 1),
                        (-1, 0.45),
                    ]
                ]
                for y, w, z, h in forma
            ]
            piezas[nombre].anillos(
                [list(reversed(r)) for r in rings],
                "Carrocería" if nombre == "Pontones" else "Carbón",
            )
        for y in (-1.63, 1.53):
            nombre = ("Trasera" if y < 0 else "Delantera") + (
                " izquierda" if lado < 0 else " derecha"
            )

            def llanta(radios, mat):
                rings = [
                    [
                        (
                            lado * (0.80 + dx),
                            y + r * math.cos(i * TAU / 24),
                            0.365 + r * math.sin(i * TAU / 24),
                        )
                        for i in range(24)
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
    for i in range(4):
        piezas["Ala delantera"].caja(
            (0, 2.46 - i * 0.109, 0.125 + i * 0.041),
            0,
            1.90 - i * 0.075,
            0.14,
            0.044,
            "Acento" if i == 3 else "Carbón",
        )
    for lado in (-1, 1):
        piezas["Ala delantera"].caja(
            (lado * 0.95, 2.26, 0.13), 0, 0.038, 0.59, 0.205, "Carrocería"
        )
        piezas["Ala trasera"].caja(
            (lado * 0.515, -2.13, 0.50), 0, 0.047, 0.54, 0.42, "Carrocería"
        )
        barra(
            "Ala trasera",
            (lado * 0.12, -1.90, 0.39),
            (lado * 0.19, -2.16, 0.83),
            0.037,
            "Carbón",
        )
    for i in range(2):
        piezas["Ala trasera"].caja(
            (0, -2.07 - i * 0.19, 0.76 + i * 0.10),
            0,
            1.03,
            0.245,
            0.072,
            "Carbón" if i == 0 else "Acento",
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
        ):
            mod = obj.modifiers.new("Cantos de carrocería", "BEVEL")
            mod.width = 0.021
            mod.segments = 3
            mod = obj.modifiers.new("Normales de panel", "WEIGHTED_NORMAL")
            mod.keep_sharp = True
            bpy.context.view_layer.objects.active = obj
            for nombre_mod in [mod.name for mod in obj.modifiers]:
                bpy.ops.object.modifier_apply(modifier=nombre_mod)
    bpy.context.scene["frente_gltf"] = "-Z"
    guardar("monoplaza")


if __name__ == "__main__":
    if "--" in sys.argv and "coche" in sys.argv[sys.argv.index("--") + 1 :]:
        coche()
    else:
        circuito()
