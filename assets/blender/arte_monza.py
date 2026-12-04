"""Acabados del parque, equipo de boxes y preparación del diorama para tiempo real."""

import math
import struct
import tempfile
import zlib
from pathlib import Path
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Vector

TAU = math.tau


def iluminar(scene, c, estudio):
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    mundo = scene.world or bpy.data.worlds.new("Luz del parque")
    scene.world = mundo
    mundo.use_nodes = True
    nodos = mundo.node_tree.nodes
    bg = nodos.get("Background") or nodos.new("ShaderNodeBackground")
    salida = nodos.get("World Output") or nodos.new("ShaderNodeOutputWorld")
    mundo.node_tree.links.new(bg.outputs[0], salida.inputs["Surface"])
    cielo = nodos.get("Cielo de Monza") or nodos.new("ShaderNodeTexSky")
    cielo.name = "Cielo de Monza"
    if hasattr(cielo, "sun_elevation"):
        cielo.sun_elevation = math.radians(32)
        cielo.sun_rotation = math.radians(145)
    mundo.node_tree.links.new(cielo.outputs[0], bg.inputs[0])
    bg.inputs["Strength"].default_value = 0.22
    luz = bpy.data.lights.new("Sol de la tarde", "SUN")
    luz.energy = 3
    luz.angle = math.radians(5)
    luz.color = (1, 0.89, 0.72)
    o = bpy.data.objects.new("Sol de la tarde", luz)
    c.objects.link(o)
    o.rotation_euler = Vector((0.55, -0.48, -0.86)).to_track_quat("-Z", "Y").to_euler()
    if estudio:
        for pos, potencia in [((2, 3, 4), 320), ((-3, -3, 2.5), 200)]:
            l = bpy.data.lights.new("Reflejo de carrocería", "AREA")
            l.energy = potencia
            l.shape = "DISK"
            l.size = 4
            o = bpy.data.objects.new(l.name, l)
            c.objects.link(o)
            o.location = pos
            o.rotation_euler = (-o.location).to_track_quat("-Z", "Y").to_euler()


def rotulo(c, pista, s, lateral, z, texto, tamano, material):
    _, u, _ = pista.marco(s)
    fuente = bpy.data.curves.new(texto, "FONT")
    fuente.body = texto
    fuente.align_x = "CENTER"
    fuente.align_y = "CENTER"
    fuente.size = tamano
    fuente.shear = 0.13
    fuente.extrude = 0.012
    fuente.resolution_u = 4
    fuente.materials.append(material)
    o = bpy.data.objects.new("Rótulo · " + texto, fuente)
    c.objects.link(o)
    o.location = pista.punto(s, lateral, z)
    o.rotation_euler = Vector((-u.x, -u.y, 0)).to_track_quat("Z", "Y").to_euler()
    # Guardar letras como malla también al exportar con Blender en segundo plano.
    dg = bpy.context.evaluated_depsgraph_get()
    m = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    obj = bpy.data.objects.new(o.name + " · relieve", m)
    c.objects.link(obj)
    obj.matrix_world = o.matrix_world.copy()
    bpy.data.objects.remove(o, do_unlink=True)


def box(c, pits, j, equipo, i, Lote, lotes, material):
    s = pits.d[j]
    p, u, _ = pits.marco(s)
    derecha = Vector((u.y, -u.x))
    centro = p + derecha * 4.2
    ang = math.atan2(-u.x, u.y)
    color = (
        "Azul",
        "Cristal",
        "Rojo",
        "Ocre",
        "Bosque",
        "Azul",
        "Cristal",
        "Azul",
        "Brotes",
        "Marfil",
    )[i]
    nombre = f"{i + 1:02}"
    base = lotes["Calle de trabajo de boxes"]
    pits.tira(base, s - 9.15, s + 9.15, -9.5, -3.2, 0.082, "Sombra", 2)
    for lateral in (-1.25, 1.25):
        q = centro + derecha * lateral
        base.caja((*q, 0.095), ang, 0.12, 5.55, 0.012, "Ocre")
    for lateral in (1, 2, 3):
        q = centro + derecha * 7 + u * (lateral * 1.15 - 2)
        for h in (0.04, 0.38, 0.72):
            base.esferoide((*q, h + 0.18), (0.48, 0.48, 0.2), "Neumático")

    def pieza(l, rol, lado, y, x, z):
        o = l.objeto(f"Box {nombre} · {rol} {lado} {y:.1f}", c)
        q = centro + derecha * x + u * y
        o.location = (*q, z + 0.086)
        o.rotation_euler.z = ang
        o["equipo_box"] = equipo
        o["gesto_box"] = rol
        o["lado_box"] = lado
        return o

    for lado in (-1, 1):
        for y in (-1.63, 1.53):
            l = Lote()
            for dy in (-0.15, 0.15):
                l.esferoide((0, dy, 0.13), (0.19, 0.105, 0.14), "Carbón")
                l.tubo((0.09 * lado, dy, 0.24), (-0.13 * lado, dy, 0.49), 0.095, color)
            pieza(l, "rodillas", lado, y, 1.68 * lado, 0)
            l = Lote()
            l.esferoide((0.025 * lado, 0, 0.26), (0.195, 0.24, 0.34), color)
            l.esferoide((-0.13 * lado, 0, 0.64), (0.18, 0.18, 0.195), "Marfil")
            l.esferoide((-0.263 * lado, 0, 0.665), (0.065, 0.158, 0.082), "Visor")
            for dy in (-0.17, 0.17):
                l.tubo((0, dy, 0.44), (-0.22 * lado, dy, 0.22), 0.074, color)
                l.tubo(
                    (-0.22 * lado, dy, 0.22),
                    (-0.51 * lado, dy * 0.48, 0.05),
                    0.062,
                    color,
                )
                l.esferoide(
                    (-0.52 * lado, dy * 0.48, 0.055), (0.073, 0.069, 0.07), "Carbón"
                )
            l.tubo((-0.49 * lado, 0, 0.04), (-0.68 * lado, 0, 0.03), 0.079, "Acero")
            pieza(l, "pistola", lado, y, 1.68 * lado, 0.42)
    for y in (-2.65, 2.85):
        signo = 1 if y > 0 else -1
        l = Lote()
        l.caja((0, 0, 0.055), 0, 0.56, 0.52, 0.08, "Ocre")
        l.tubo((0, 0, 0.14), (0, signo * 0.76, 0.87), 0.045, "Acero")
        for lado in (-1, 1):
            l.esferoide((lado * 0.29, 0, 0.09), (0.068, 0.1, 0.1), "Neumático")
        pieza(l, "gato", signo, y, 0, 0)


def parque(c, pista, lotes, material):
    # Caminos de servicio y plataformas de espectadores siguen los contornos de la pista.
    for a, b, lado in [
        (350, 810, 1),
        (1080, 1780, -1),
        (2410, 2720, 1),
        (3220, 3620, -1),
        (4340, 4850, 1),
        (5260, 5580, -1),
    ]:
        pista.tira(
            lotes["Senderos del parque"],
            a,
            b,
            lado * 41,
            lado * 45,
            -0.074,
            "Piedra",
            8,
        )
    l = lotes["Festejo de tribunas"]
    for grupo, s in enumerate((28, 175, 937, 1210, 2340, 3970, 5170)):
        for k in range(4):
            d = s + k * 7
            lado = 1 if grupo not in (3, 5) else -1
            p, u, n = pista.marco(d)
            p += n * lado * 26
            h = 7.5 + k % 2 * 0.45
            l.tubo((*p, 0), (*p, h), 0.074, "Acero", 6)
            for fr, col in enumerate(("Verde", "Marfil", "Rojo")):
                a = fr * 0.86
                b = a + 0.86
                vs = []
                for w in (a, b):
                    q = p + u * w + n * (0.21 * math.sin(w * 2 + k))
                    for z in (h - 1.25, h):
                        vs.append((*q, z - 0.12 * w))
                l.forma(vs, [(0, 2, 3, 1)], col)
    for s, lado in ((970, -1), (2200, 1), (3910, 1), (5120, -1)):
        l = lotes["Protecciones y vías de escape"]
        for k in range(28):
            p, u, n = pista.marco(s + k * 1.8)
            q = p + n * lado * 36
            l.caja(
                (*q, 0.02),
                math.atan2(u.y, u.x),
                1.78,
                1.15,
                0.92,
                ("Rojo", "Marfil")[k // 5 % 2],
            )
    # Edificios de hospitalidad junto a la recta, con fachadas, marquesinas y nervios.
    for s in (95, 150, 205):
        p, u, n = pista.marco(s)
        p += n * 58
        ang = math.atan2(u.y, u.x)
        l = lotes["Hospitalidad y terrazas"]
        l.caja((*p, -0.05), ang, 45, 15, 2.9, "Hormigón")
        l.caja((*p, 2.85), ang, 43, 14, 3.15, "Cristal")
        l.caja((*p, 5.95), ang, 47, 17, 0.35, "Marfil")
        for j in range(-20, 21, 4):
            q = p + u * j - n * 7.1
            l.caja((*q, 2.85), ang, 0.18, 0.23, 3.12, "Acero")


def superficies(material):
    # Texturas periódicas empaquetadas en el .blend y en el GLB. UV en metros.
    rng = np.random.default_rng(9590)
    n = 256
    for nombre, color, metros, grano in [
        ("Asfalto", (62, 65, 66), 6, 0.07),
        ("Sombra", (82, 87, 89), 8, 0.05),
        ("Césped", (111, 137, 69), 38, 0.11),
        ("Grava", (192, 166, 131), 4, 0.14),
        ("Vía", (59, 63, 65), 12, 0.072),
        ("Prado claro", (125, 148, 101), 64, 0.095),
        ("Prado", (117, 142, 96), 64, 0.095),
        ("Prado umbrío", (109, 135, 92), 64, 0.095),
    ]:
        m = material(nombre)
        nt = m.node_tree
        ruido = rng.normal(0, 1, (n, n))
        # Ruido periódico de varias escalas para que el césped no dibuje una cuadrícula al alejar la cámara.
        campo = np.zeros((n, n))
        for k, peso in ((4, 0.45), (9, 0.26), (21, 0.16)):
            nodos = rng.normal(0, 1, (k, k))
            coord = np.arange(n) * k / n
            i = coord.astype(int)
            f = coord - i
            f = f * f * (3 - 2 * f)
            a = nodos[i[:, None], i]
            b = nodos[i[:, None], (i + 1) % k]
            d = nodos[((i + 1) % k)[:, None], i]
            e = nodos[((i + 1) % k)[:, None], (i + 1) % k]
            campo += peso * (
                (a * (1 - f) + b * f) * (1 - f[:, None])
                + (d * (1 - f) + e * f) * f[:, None]
            )
        rgb = np.clip(
            np.array(color)[None, None, :]
            * (1 + grano * (ruido + 0.7 * campo))[:, :, None],
            0,
            255,
        ).astype(np.uint8)

        def bloque(k, datos):
            return (
                struct.pack(">I", len(datos))
                + k
                + datos
                + struct.pack(">I", zlib.crc32(k + datos) & 0xFFFFFFFF)
            )

        png = (
            b"\x89PNG\r\n\x1a\n"
            + bloque(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0))
            + bloque(
                b"IDAT",
                zlib.compress(b"".join(b"\x00" + fila.tobytes() for fila in rgb)),
            )
            + bloque(b"IEND", b"")
        )
        nombre_img = "PitWall · " + nombre
        vieja = bpy.data.images.get(nombre_img)
        with tempfile.TemporaryDirectory() as td:
            ruta = Path(td) / (nombre + ".png")
            ruta.write_bytes(png)
            img = bpy.data.images.load(str(ruta))
            img.filepath_raw = "//Texturas/" + nombre + ".png"
            img.pack(data=png, data_len=len(png))
        if vieja:
            vieja.user_remap(img)
            bpy.data.images.remove(vieja)
        img.name = nombre_img
        tex = nt.nodes.get(nombre_img) or nt.nodes.new("ShaderNodeTexImage")
        tex.name = nombre_img
        tex.image = img
        nt.links.new(
            tex.outputs["Color"], nt.nodes.get("Principled BSDF").inputs["Base Color"]
        )
        for obj in bpy.context.scene.objects:
            if obj.type != "MESH" or m.name not in obj.data.materials:
                continue
            mesh = obj.data
            if mesh.uv_layers:
                continue
            uv = mesh.uv_layers.new(name="Metros")
            v = np.empty(len(mesh.vertices) * 3, np.float32)
            mesh.vertices.foreach_get("co", v)
            indices = np.empty(len(mesh.loops), np.int32)
            mesh.loops.foreach_get("vertex_index", indices)
            uv.data.foreach_set("uv", (v.reshape(-1, 3)[indices, :2] / metros).ravel())


def optimizar_exportacion(c):
    # Dividir las familias dispersas para que cámara y sombras descarten las zonas lejanas.
    # Un único material con color por vértice evita separar postes, troncos y asientos por tono.
    mat = bpy.data.materials.new("Colores del parque")
    mat.use_nodes = True
    vert = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    vert.layer_name = "Tinte"
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.9
    mat.node_tree.links.new(vert.outputs["Color"], bsdf.inputs["Base Color"])
    familias = (
        "Arboleda del parque",
        "Biondas y postes",
        "Tribunas y asientos",
        "Sombras del arbolado",
    )
    for nombre in familias:
        o = c.objects.get(nombre)
        if not o:
            continue
        mesh = o.data
        verts = [tuple(v.co) for v in mesh.vertices]
        pal = [tuple(m.diffuse_color) for m in mesh.materials]
        zonas = defaultdict(list)
        for f in mesh.polygons:
            ids = tuple(f.vertices)
            x, y, _ = verts[ids[0]]
            zonas[math.floor(x / 190), math.floor(y / 190)].append(
                (ids, pal[f.material_index])
            )
        for (x, y), caras in zonas.items():
            puntos = []
            colores = []
            indices = {}
            poligonos = []
            for ids, col in caras:
                cara = []
                for i in ids:
                    key = (i, col)
                    if key not in indices:
                        indices[key] = len(puntos)
                        puntos.append(verts[i])
                        colores.extend(col)
                    cara.append(indices[key])
                poligonos.append(cara)
            m = bpy.data.meshes.new(nombre)
            m.from_pydata(puntos, [], poligonos)
            m.materials.append(mat)
            tinta = m.color_attributes.new(
                name="Tinte", type="BYTE_COLOR", domain="POINT"
            )
            tinta.data.foreach_set("color", np.array(colores, dtype=np.float32))
            m.color_attributes.active_color = tinta
            nuevo = bpy.data.objects.new(f"{nombre} {x} {y}", m)
            c.objects.link(nuevo)
            nuevo["zona_parque"] = True
        bpy.data.objects.remove(o, do_unlink=True)


def maqueta(c, pista, pits, Lote, material, colores):
    """Miniatura para ver la carrera entera. La línea central y los cruces son comunes."""
    from mathutils import kdtree
    import random

    rng = random.Random(20240901)
    colores.update(
        {
            "Prado claro": "8fa87b",
            "Prado": "799969",
            "Prado umbrío": "69875e",
            "Borde de prado": "718658",
            "Humus": "61533e",
            "Estrato": "b5986b",
            "Corte": "8e7758",
            "Zócalo": "394e50",
            "Vía": "41454b",
            "Arce": "b6ac55",
            "Bosque profundo": "325f4d",
            "Encina": "54794e",
            "Sauce": "78935a",
            "Sombra de copa": "54744e",
            "Terraza": "c7ab81",
            "Goma depositada": "36393c",
            "Camino de servicio": "b3a48b",
        }
    )
    muestras = [pista.marco(s)[0] for s in range(0, int(pista.total), 8)]
    kd = kdtree.KDTree(len(muestras))
    for i, p in enumerate(muestras):
        kd.insert((*p, 0), i)
    kd.balance()
    contorno = []
    for i in range(96):
        a = i * TAU / 96
        n = Vector((math.cos(a), math.sin(a)))
        borde = max(muestras, key=lambda p: p.dot(n))
        contorno.append(
            borde + n * (88 + 11 * math.sin(3 * a + 0.4) + 7 * math.cos(5 * a))
        )

    def dentro(x, y):
        entra = False
        for a, b in zip(contorno, contorno[1:] + contorno[:1]):
            if (a.y > y) != (b.y > y) and x < (b.x - a.x) * (y - a.y) / (
                b.y - a.y
            ) + a.x:
                entra = not entra
        return entra

    def relieve(x, y):
        d = kd.find((x, y, 0))[2]
        return -1.1 + min(1, max(0, (d - 50) / 65)) * (
            3 + 2 * math.sin(x * 0.016 + y * 0.012)
        )

    familias = defaultdict(Lote)
    suelo = familias["Terraplén"]
    rings = []
    for factor, h, col in [
        (1.005, -54, "Zócalo"),
        (1.014, -47, "Corte"),
        (1.008, -38, "Estrato"),
        (1.012, -34, "Corte"),
        (1.008, -18, "Humus"),
        (1, -6, "Borde de prado"),
        (0.995, -1, "Prado"),
    ]:
        ring = [(p.x * factor, p.y * factor, h) for p in contorno]
        if rings:
            anterior = rings[-1]
            N = len(ring)
            suelo.forma(
                anterior + ring,
                [(j, (j + 1) % N, (j + 1) % N + N, j + N) for j in range(N)],
                col,
            )
        rings.append(ring)
    for k in range(18, 0, -1):
        fuera = rings[-1]
        fac = (k - 1) / 18 * 0.995
        interior = [
            (p.x * fac, p.y * fac, relieve(p.x * fac, p.y * fac)) for p in contorno
        ]
        for j in range(len(interior)):
            i = (j + 1) % len(interior)
            x, y, _ = interior[j]
            valor = math.sin(x * 0.006 + y * 0.003) + 0.6 * math.cos(
                y * 0.009 - x * 0.003
            )
            tono = (
                "Prado claro"
                if valor > 0.75
                else "Prado umbrío"
                if valor < -0.5
                else "Prado"
            )
            suelo.forma(
                [fuera[j], fuera[i], interior[i], interior[j]],
                [(0, 1, 2), (0, 2, 3)],
                tono,
            )
        rings.append(interior)
    via = familias["Asfalto de la maqueta"]
    pista.tira(via, 0, pista.total, -13.5, 13.5, 1, "Vía", 7)
    for signo in (-1, 1):
        pista.tira(via, 0, pista.total, signo * 13.35, signo * 14.2, 1.18, "Marfil", 7)
    # Arcenes de rescate, escapatorias de grava con profundidad variable y huella de frenada.
    for inicio, largo, lado in [
        (935, 210, -1),
        (2010, 250, 1),
        (2540, 230, -1),
        (2910, 210, -1),
        (3900, 315, 1),
        (5060, 420, 1),
    ]:
        ultimo = None
        for j in range(25):
            f = j / 24
            p, u, n = pista.marco(inicio + f * largo)
            borde = 26 + 21 * math.sin(math.pi * f) ** 0.85
            extremos = [(*(p + n * lado * d), 0.88) for d in (17, borde)]
            if ultimo:
                via.forma([*ultimo, *extremos[::-1]], [(0, 1, 2), (0, 2, 3)], "Grava")
            ultimo = extremos
        pista.tira(
            via, inicio - 100, inicio + 32, -2.0, 2.0, 1.09, "Goma depositada", 8
        )
        pista.tira(
            via,
            inicio - 20,
            inicio + largo,
            lado * 50,
            lado * 56,
            0.40,
            "Camino de servicio",
            8,
        )
    for d, lado, largo in [
        (970, -1, 150),
        (1150, 1, 118),
        (2220, 1, 145),
        (2730, -1, 145),
        (3955, 1, 175),
        (4190, -1, 125),
        (5240, 1, 262),
    ]:
        for j in range(int(largo / 10)):
            a = d - 38 + j * 10
            pista.tira(
                via,
                a,
                a + 10,
                lado * 12,
                lado * 15.8,
                1.34,
                "Rojo" if j % 2 == 0 else "Marfil",
                4,
            )
            pista.tira(via, a, a + 10, lado * 16, lado * 25, 1.09, "Verde", 6)
    pits.tira(via, 0, pits.total, -4.7, 4.7, 1.4, "Sombra", 6)
    # Arboledas con dosel continuo, claros de acceso y arbolado aislado.
    bosque = familias["Arboledas de la maqueta"]
    sombras = familias["Sombras de la maqueta"]
    for grupo in range(180):
        cx = rng.uniform(-710, 710)
        cy = rng.uniform(-1180, 1180)
        ancho = rng.uniform(19, 64)
        col = rng.choice(("Bosque profundo", "Encina", "Sauce", "Encina", "Arce"))
        for _ in range(rng.randrange(11, 27)):
            x = cx + rng.gauss(0, ancho * 0.57)
            y = cy + rng.gauss(0, ancho * 0.64)
            if not dentro(x, y) or kd.find((x, y, 0))[2] < 46:
                continue
            if -665 < x < -472 and -740 < y < -305:
                continue
            if abs(x) < 105 and abs(y) < 95:
                continue
            h = rng.uniform(16, 32)
            r = rng.uniform(0.29, 0.46) * h
            z = relieve(x, y)
            bosque.tubo((x, y, z), (x, y, z + h * 0.52), 1.2, "Tronco", 5)
            bosque.copa(
                x,
                y,
                z + h * 0.21,
                r,
                h * 0.8,
                col,
                [
                    (0, 0.36, 0),
                    (0.23, 0.91, 0.14),
                    (0.52, 1, -0.14),
                    (0.82, 0.62, 0.12),
                    (1, 0.13, 0),
                ],
            )
            sombras.forma(
                [
                    (
                        x + 5 + r * 1.3 * math.cos(j * TAU / 10),
                        y - 2 + r * math.sin(j * TAU / 10),
                        z + 0.55,
                    )
                    for j in range(10)
                ],
                [tuple(range(10))],
                "Sombra de copa",
            )
    # Pabellones del paddock, terrazas sobre las gradas y torres de iluminación.
    edificios = familias["Arquitectura de la maqueta"]
    loma = familias["Accesos al paddock"]
    pista.tira(loma, pista.total - 305, pista.total, -62, -37, 0.52, "Sombra", 8)
    pista.tira(loma, 0, 308, -63, -30, 0.52, "Sombra", 8)
    for s in range(8, 284, 20):
        p, u, n = pista.marco(s)
        q = p - n * 58
        ang = math.atan2(u.y, u.x)
        edificios.caja((*q, 0.6), ang, 13, 4.4, 4.1, "Marfil")
        edificios.caja(
            (*(q + u * 8), 0.65), ang, 3.8, 4, 3.4, "Rojo" if s % 3 else "Carbón"
        )
    for s, lado, largo in [
        (70, 1, 188),
        (248, 1, 108),
        (1025, -1, 125),
        (2280, 1, 100),
        (3970, -1, 150),
        (5240, 1, 135),
    ]:
        p, u, n = pista.marco(s)
        p += n * lado * 35
        ang = math.atan2(u.y, u.x)
        for fila in range(7):
            q = p + n * lado * fila * 2.7
            edificios.caja(
                (*q, 0),
                ang,
                largo,
                3,
                fila * 1.9 + 2,
                ("Rojo", "Marfil", "Verde")[fila // 3],
            )
        q = p + n * lado * 15
        for j in (-0.42, -0.16, 0.16, 0.42):
            poste = q + u * largo * j
            edificios.tubo((*poste, 2), (*poste, 21), 0.73, "Acero")
        edificios.caja((*q, 21), ang, largo + 8, 12, 2, "Carbón")
        edificios.caja((*q, 23), ang, largo + 8, 13, 0.8, "Marfil")
    for s in (62, 115, 168, 221, 274):
        p, u, n = pista.marco(s)
        q = p - n * 46
        ang = math.atan2(u.y, u.x)
        edificios.caja((*q, 0), ang, 48, 26, 9, "Hormigón")
        edificios.caja((*q, 9), ang, 47, 26.5, 5, "Cristal")
        edificios.caja((*q, 14), ang, 51, 28, 1.5, "Marfil")
        edificios.caja((*q, 15.5), ang, 32, 14, 1, "Acero")
    for nombre, lote in familias.items():
        obj = lote.objeto("Maqueta · " + nombre, c)
        obj["solo_panorama"] = True
        obj.hide_render = True
        obj.hide_set(True)
