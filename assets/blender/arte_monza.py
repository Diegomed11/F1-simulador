"""Acabados del parque, equipo de boxes y preparación del diorama para tiempo real."""

import math
import json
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
    if not estudio:
        hdr = (
            Path(__file__).resolve().parents[2]
            / "web/public/models/parque/cielo-seco.hdr"
        )
        entorno = nodos.get("Cielo fotográfico") or nodos.new(
            "ShaderNodeTexEnvironment"
        )
        entorno.name = "Cielo fotográfico"
        entorno.image = bpy.data.images.get(hdr.name) or bpy.data.images.load(str(hdr))
        entorno.image.pack()
        mundo.node_tree.links.new(entorno.outputs[0], bg.inputs[0])
        bg.inputs["Strength"].default_value = 0.42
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
    rotulo_fachada(
        c, pista.punto(s, lateral, z), (-u.x, -u.y, 0), texto, tamano, material
    )


def rotulo_fachada(c, punto, normal, texto, tamano, material):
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
    o.location = punto
    o.rotation_euler = Vector(normal).to_track_quat("Z", "Y").to_euler()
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
            perfiles = (
                (0.247, 0.03),
                (0.327, 0.002),
                (0.361, 0.034),
                (0.367, 0.16),
                (0.356, 0.295),
                (0.327, 0.322),
                (0.247, 0.307),
                (0.247, 0.03),
            )
            for (r1, h1), (r2, h2) in zip(perfiles, perfiles[1:]):
                for k in range(20):
                    vs = [
                        (q.x + r * math.cos(a), q.y + r * math.sin(a), h + z)
                        for r, z, a in (
                            (r1, h1, k * TAU / 20),
                            (r1, h1, (k + 1) * TAU / 20),
                            (r2, h2, (k + 1) * TAU / 20),
                            (r2, h2, k * TAU / 20),
                        )
                    ]
                    base.forma(vs, [(0, 1, 2, 3)], "Neumático")

    def pieza(l, rol, lado, y, x, z):
        o = l.objeto(f"Box {nombre} · {rol} {lado} {y:.1f}", c)
        q = centro + derecha * x + u * y
        o.location = (*q, z + 0.086)
        o.rotation_euler.z = ang
        o["equipo_box"] = equipo
        o["gesto_box"] = rol
        o["lado_box"] = lado
        if rol != "gato":
            for cara in o.data.polygons:
                cara.use_smooth = cara.loop_total <= 4
        return o

    for lado in (-1, 1):
        for y in (-1.63, 1.53):
            l = Lote()
            for dy in (-0.15, 0.15):
                l.esferoide((0, dy, 0.13), (0.19, 0.105, 0.14), "Carbón")
                l.tubo((0.09 * lado, dy, 0.24), (-0.13 * lado, dy, 0.49), 0.095, color)
            pieza(l, "rodillas", lado, y, 1.68 * lado, 0)
            l = Lote()
            l.esferoide((0.025 * lado, 0, 0.26), (0.175, 0.235, 0.30), color, 16)
            l.esferoide((0.046 * lado, 0, 0.086), (0.18, 0.198, 0.068), "Grafito", 14)
            l.esferoide((-0.007 * lado, 0, 0.50), (0.105, 0.107, 0.102), "Carbón", 14)
            l.esferoide((-0.11 * lado, 0, 0.624), (0.155, 0.145, 0.177), "Marfil", 20)
            l.esferoide((-0.221 * lado, 0, 0.644), (0.060, 0.141, 0.061), "Visor", 18)
            l.esferoide((-0.232 * lado, 0, 0.568), (0.042, 0.116, 0.048), color, 14)
            l.tubo(
                (0.085 * lado, -0.167, 0.422),
                (0.085 * lado, 0.167, 0.422),
                0.018,
                "Marfil",
                8,
            )
            for oreja in (-1, 1):
                l.esferoide(
                    (-0.091 * lado, oreja * 0.138, 0.638),
                    (0.059, 0.014, 0.055),
                    "Grafito",
                    12,
                )
            for dy in (-0.17, 0.17):
                l.esferoide((0, dy, 0.411), (0.081, 0.089, 0.084), color, 14)
                l.tubo((0, dy, 0.44), (-0.22 * lado, dy, 0.22), 0.070, color)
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
            l.tubo(
                (-0.51 * lado, 0, 0.040), (-0.48 * lado, 0, -0.051), 0.028, "Grafito", 8
            )
            l.tubo(
                (-0.48 * lado, 0, -0.051),
                (-0.36 * lado, 0.100, -0.16),
                0.014,
                "Carbón",
                7,
            )
            pieza(l, "pistola", lado, y, 1.68 * lado, 0.42)
    for y in (-2.65, 2.85):
        signo = 1 if y > 0 else -1
        l = Lote()
        l.caja((0, 0, 0.055), 0, 0.56, 0.52, 0.08, "Ocre")
        l.tubo((0, 0, 0.14), (0, signo * 0.76, 0.87), 0.045, "Acero")
        for lado in (-1, 1):
            l.esferoide((lado * 0.29, 0, 0.09), (0.068, 0.1, 0.1), "Neumático")
        # Los dos operarios sostienen el mango y acompañan la retirada del gato.
        for lado in (-1, 1):
            l.esferoide(
                (lado * 0.14, signo * 0.92, 0.089), (0.096, 0.17, 0.080), "Carbón", 14
            )
            l.tubo(
                (lado * 0.14, signo * 0.96, 0.17),
                (lado * 0.15, signo * 0.90, 0.60),
                0.077,
                color,
                10,
            )
            l.tubo(
                (lado * 0.15, signo * 0.90, 0.60),
                (lado * 0.11, signo * 0.84, 0.88),
                0.092,
                color,
                10,
            )
        l.esferoide((0, signo * 0.83, 1.06), (0.235, 0.159, 0.32), color, 18)
        l.esferoide((0, signo * 0.86, 0.87), (0.218, 0.139, 0.061), "Grafito", 16)
        l.esferoide((0, signo * 0.75, 1.50), (0.148, 0.152, 0.176), "Marfil", 20)
        l.esferoide((0, signo * 0.635, 1.514), (0.137, 0.057, 0.055), "Visor", 16)
        for lado in (-1, 1):
            l.tubo(
                (lado * 0.184, signo * 0.82, 1.26),
                (lado * 0.218, signo * 0.66, 1.07),
                0.065,
                color,
                10,
            )
            l.tubo(
                (lado * 0.218, signo * 0.66, 1.07),
                (lado * 0.108, signo * 0.73, 0.89),
                0.050,
                color,
                10,
            )
            l.esferoide(
                (lado * 0.106, signo * 0.74, 0.88), (0.054, 0.055, 0.05), "Carbón", 14
            )
        l.tubo(
            (-0.17, signo * 0.76, 0.87), (0.17, signo * 0.76, 0.87), 0.029, "Acero", 8
        )
        operario = pieza(l, "gato", signo, y, 0, 0)
        for cara in operario.data.polygons:
            if cara.loop_total == 4 and cara.index > 70:
                cara.use_smooth = True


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


def publico(c, Lote, asistentes):
    """Las personas reutilizan 18 mallas. Blender exporta matrices EXT_mesh_gpu_instancing."""
    ropa = ("Tifosi", "Grana", "Crema", "Marfil", "Azul", "Carbón")
    piel = ("Arena", "Piel oliva", "Piel oscura")
    mallas = []
    for i in range(18):
        l = Lote()
        tono = ropa[i % len(ropa)]
        cara = piel[i // 6]
        l.esferoide((0, -0.045, 0.48), (0.218, 0.155, 0.29), tono)
        l.esferoide((0, -0.06, 0.846), (0.114, 0.113, 0.145), cara)
        l.esferoide(
            (0, -0.038, 0.936),
            (0.115, 0.116, 0.068),
            ("Tifosi", "Carbón", "Cabello")[i % 3],
        )
        if i % 3 != 2:
            l.caja((0, -0.152, 0.934), 0, 0.155, 0.088, 0.014, tono)
        for lado in (-1, 1):
            l.tubo(
                (lado * 0.16, -0.04, 0.64), (lado * 0.22, -0.16, 0.40), 0.072, tono, 6
            )
            l.tubo(
                (lado * 0.22, -0.16, 0.40), (lado * 0.14, -0.32, 0.36), 0.050, cara, 6
            )
            l.tubo(
                (lado * 0.087, -0.055, 0.255),
                (lado * 0.12, -0.38, 0.234),
                0.080,
                "Carbón",
                6,
            )
            l.tubo(
                (lado * 0.12, -0.38, 0.234),
                (lado * 0.13, -0.43, 0.015),
                0.065,
                "Asiento oscuro",
                6,
            )
        o = l.objeto(f"Afición {i:02}", c)
        m = o.data
        vert = m.color_attributes.new(name="Tinte", type="BYTE_COLOR", domain="CORNER")
        color = np.empty((len(m.loops), 4), dtype=np.float32)
        for f in m.polygons:
            color[f.loop_start : f.loop_start + f.loop_total] = m.materials[
                f.material_index
            ].diffuse_color
        vert.data.foreach_set("color", color.ravel())
        m.color_attributes.active_color = vert
        mat = bpy.data.materials.get(f"Espectadores {i:02}") or bpy.data.materials.new(
            f"Espectadores {i:02}"
        )
        mat.use_nodes = True
        mat["publico"] = i
        nodo = mat.node_tree.nodes.get("Camisetas") or mat.node_tree.nodes.new(
            "ShaderNodeVertexColor"
        )
        nodo.name = "Camisetas"
        nodo.layer_name = "Tinte"
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = 0.89
        mat.node_tree.links.new(nodo.outputs[0], bsdf.inputs["Base Color"])
        m.materials.clear()
        m.materials.append(mat)
        mallas.append(m)
        bpy.data.objects.remove(o, do_unlink=True)
    padres = {}
    for stand, p, ang, i, escala in asistentes:
        if stand not in padres:
            padre = bpy.data.objects.new(f"Grada · {stand:.0f} m", None)
            c.objects.link(padre)
            padres[stand] = padre
        o = bpy.data.objects.new(f"Afición {i:02}", mallas[i])
        c.objects.link(o)
        o.parent = padres[stand]
        o.location = p
        o.rotation_euler.z = ang
        o.scale = (escala,) * 3


def suelo_nativo(c):
    raiz = Path(__file__).resolve().parents[2]
    registro = json.loads(
        (raiz / "web/public/models/parque/registro.json").read_text(encoding="utf8")
    )
    afin = np.array(registro["afin"])
    inv = np.linalg.inv(afin[:, :2])
    vertices = []
    for u, v in ((0, 1), (1, 1), (1, 0), (0, 0)):
        x, z = inv @ (
            np.array([u * registro["ancho"], v * registro["alto"]]) - afin[:, 2]
        )
        vertices.append((x, -z, -0.145))
    mat = bpy.data.materials.get("Parque AGEA · pista") or bpy.data.materials.new(
        "Parque AGEA · pista"
    )
    mat.use_nodes = True
    nt = mat.node_tree
    for nodo in list(nt.nodes):
        if nodo.type not in {"BSDF_PRINCIPLED", "OUTPUT_MATERIAL"}:
            nt.nodes.remove(nodo)
    tex = nt.nodes.get("Ortofoto") or nt.nodes.new("ShaderNodeTexImage")
    tex.name = "Ortofoto"
    tex.image = bpy.data.images.get("parque_2024.jpg") or bpy.data.images.load(
        str(raiz / "assets/blender/texturas/parque_2024.jpg")
    )
    tex.image.pack()
    bsdf = nt.nodes.get("Principled BSDF")
    # La ortofoto conserva el color y el doble detalle de escala métrica da textura al primer plano.
    esc = nt.nodes.new("ShaderNodeVectorMath")
    esc.operation = "SCALE"
    esc.inputs["Scale"].default_value = 0.39
    nt.links.new(
        nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"], esc.inputs[0]
    )
    detalle = nt.nodes.new("ShaderNodeTexImage")
    ruta = raiz / "web/public/models/parque/suelo-detalle.png"
    detalle.image = bpy.data.images.get(ruta.name) or bpy.data.images.load(str(ruta))
    detalle.image.colorspace_settings.name = "Non-Color"
    detalle.image.pack()
    nt.links.new(esc.outputs[0], detalle.inputs[0])
    base = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex.outputs[0], base.inputs[0])
    canales = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(detalle.outputs[0], canales.inputs[0])
    verde = nt.nodes.new("ShaderNodeMath")
    verde.operation = "SUBTRACT"
    nt.links.new(base.outputs["Green"], verde.inputs[0])
    nt.links.new(base.outputs["Blue"], verde.inputs[1])
    mascara = nt.nodes.new("ShaderNodeMapRange")
    mascara.inputs["From Min"].default_value = 0.012
    mascara.inputs["From Max"].default_value = 0.12
    nt.links.new(verde.outputs[0], mascara.inputs[0])
    micro = nt.nodes.new("ShaderNodeMixRGB")
    nt.links.new(mascara.outputs[0], micro.inputs[0])
    nt.links.new(canales.outputs["Green"], micro.inputs[1])
    nt.links.new(canales.outputs["Red"], micro.inputs[2])
    mezcla = nt.nodes.new("ShaderNodeMixRGB")
    mezcla.blend_type = "OVERLAY"
    mezcla.inputs[0].default_value = 0.56
    nt.links.new(tex.outputs[0], mezcla.inputs[1])
    nt.links.new(micro.outputs[0], mezcla.inputs[2])
    nt.links.new(mezcla.outputs[0], bsdf.inputs["Base Color"])
    relieve = nt.nodes.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.22
    relieve.inputs["Distance"].default_value = 0.026
    nt.links.new(micro.outputs[0], relieve.inputs["Height"])
    nt.links.new(relieve.outputs[0], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 1
    m = bpy.data.meshes.new("Suelo del parque")
    m.from_pydata(vertices, [], [(0, 1, 2, 3)])
    m.materials.append(mat)
    uv = m.uv_layers.new(name="AGEA")
    uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    o = bpy.data.objects.new("Suelo del parque · AGEA 2024", m)
    c.objects.link(o)
    o["solo_blender"] = True
    o["atribucion"] = registro["credito"]
    with bpy.data.libraries.load(
        str(raiz / "assets/blender/parque_monza.blend"), link=False
    ) as (src, dst):
        dst.objects = [
            n for n in src.objects if n.startswith(("Serraglio ·", "Podio ·"))
        ]
    for pieza in dst.objects:
        c.objects.link(pieza)
        pieza["solo_blender"] = True
    # El visor carga la misma imagen del GLB aéreo y comparte esa textura en la cámara de pista.
    bpy.data.objects["Terreno"].hide_render = True
    bpy.data.objects["Terreno"].hide_set(True)


def cerramientos(c, pista, distancia_valla):
    mat = bpy.data.materials.get("Malla romboidal") or bpy.data.materials.new(
        "Malla romboidal"
    )
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    img = nt.nodes.get("Alambre") or nt.nodes.new("ShaderNodeTexImage")
    img.name = "Alambre"
    ruta = Path(__file__).parent / "texturas/malla-romboidal.png"
    img.image = bpy.data.images.get(ruta.name) or bpy.data.images.load(str(ruta))
    img.image.pack()
    nt.links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
    corte = nt.nodes.get("Trama") or nt.nodes.new("ShaderNodeMath")
    corte.name = "Trama"
    corte.operation = "GREATER_THAN"
    corte.inputs[1].default_value = 0.29
    nt.links.new(img.outputs["Alpha"], corte.inputs[0])
    nt.links.new(corte.outputs[0], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.37
    bsdf.inputs["Roughness"].default_value = 0.65
    tramos = (
        (0, 317, 1),
        (791, 1101, 1),
        (1120, 1270, -1),
        (2080, 2400, 1),
        (2690, 2790, -1),
        (2890, 3080, 1),
        (3840, 4110, -1),
        (4980, 5270, 1),
        (pista.total - 223, pista.total, 1),
    )
    for inicio, fin, lado in tramos:
        vs = []
        caras = []
        uvs = []
        for s in range(int(inicio // 8) * 8, int(fin) - 7, 8):
            if s % 160 >= 104:
                continue
            for a, b in ((1.04, 3.21), (3.21, 3.53)):
                q = len(vs)
                for d, h in ((s, a), (s + 8, a), (s + 8, b), (s, b)):
                    despl = distancia_valla(d, lado) - (0.34 if h > 3.22 else 0)
                    vs.append(pista.punto(d, lado * despl, h))
                    uvs.append((d / 0.72, h / 0.72))
                caras.append((q, q + 1, q + 2, q + 3))
        m = bpy.data.meshes.new("Paños de protección")
        m.from_pydata(vs, [], caras)
        m.materials.append(mat)
        uv = m.uv_layers.new(name="Paso del alambre")
        uv.data.foreach_set("uv", np.asarray(uvs, dtype=np.float32).ravel())
        obj = bpy.data.objects.new(f"Cerramiento {inicio:.0f}", m)
        c.objects.link(obj)
        obj["alambrada"] = True


def bosque_fotografico(c, pista, pits, ocupados):
    """Distribuye las copas según el vuelo de 2024 y deja abiertos los corredores del circuito."""
    from mathutils import kdtree

    raiz = Path(__file__).resolve().parents[2]
    carpeta = raiz / "assets/blender/texturas"
    registro = json.loads(
        (raiz / "web/public/models/parque/registro.json").read_text(encoding="utf8")
    )
    afin = np.array(registro["afin"])
    imagen = bpy.data.images.load(str(carpeta / "dosel.png"))
    imagen.colorspace_settings.name = "Non-Color"
    w, h = imagen.size
    datos = np.empty(h * w * 4, dtype=np.float32)
    imagen.pixels.foreach_get(datos)
    altura = np.flipud(datos.reshape(h, w, 4)[:, :, 0]) * 25.5
    bpy.data.images.remove(imagen)
    mat = bpy.data.materials.get("Dosel del parque") or bpy.data.materials.new(
        "Dosel del parque"
    )
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.94
    tex = nt.nodes.get("Fotogrametría") or nt.nodes.new("ShaderNodeTexImage")
    tex.name = "Fotogrametría"
    tex.image = bpy.data.images.get("follaje.png") or bpy.data.images.load(
        str(carpeta / "follaje.png")
    )
    tex.image.pack()
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    umbral = nt.nodes.get("Recorte de hojas") or nt.nodes.new("ShaderNodeMath")
    umbral.name = "Recorte de hojas"
    umbral.operation = "GREATER_THAN"
    umbral.inputs[1].default_value = 0.33
    nt.links.new(tex.outputs["Alpha"], umbral.inputs[0])
    nt.links.new(umbral.outputs[0], bsdf.inputs["Alpha"])
    proporciones = json.loads((carpeta / "follaje.json").read_text(encoding="utf8"))
    puntos = [
        camino.marco(s)[0]
        for camino in (pista, pits)
        for s in range(0, int(camino.total), 8)
    ]
    kd = kdtree.KDTree(len(puntos))
    for i, p in enumerate(puntos):
        kd.insert((*p, 0), i)
    kd.balance()
    rng = np.random.default_rng(95902024)
    zonas = defaultdict(list)
    for xx in np.arange(-1010, 1010, 16):
        for yy in np.arange(-1380, 1370, 16):
            x, y = xx + rng.uniform(-6, 6), yy + rng.uniform(-6, 6)
            px, py = afin @ (x, -y, 1)
            u, v = (
                round(px / registro["ancho"] * (w - 1)),
                round(py / registro["alto"] * (h - 1)),
            )
            if not (0 <= u < w and 0 <= v < h):
                continue
            copa = altura[v, u]
            if copa < 2.1 or rng.random() > min(0.94, copa / 11):
                continue
            if kd.find((x, y, 0))[2] < 24 or any(
                (p.x - x) ** 2 + (p.y - y) ** 2 < r * r for p, r in ocupados
            ):
                continue
            tam = rng.uniform(0.86, 1.20) * (copa * 0.67 + 7.5)
            especie = int(rng.random() < 0.32)
            n = 6 * especie + int(rng.integers(6))
            zonas[math.floor(x / 200), math.floor(y / 200)].append(
                (x, y, tam, n, rng.uniform(0, math.pi))
            )
    for (ix, iy), arboles in zonas.items():
        vertices = []
        uvs = []
        caras = []
        for x, y, tam, n, a in arboles:
            for j in (0, 1):
                k = (n // 6) * 6 + (n + 2 * j) % 6
                radio = tam * proporciones[k] * 0.5
                dx = math.cos(a + j * math.pi * 0.5) * radio
                dy = math.sin(a + j * math.pi * 0.5) * radio
                q = len(vertices)
                vertices.extend(
                    [
                        (x - dx, y - dy, -0.13),
                        (x + dx, y + dy, -0.13),
                        (x + dx, y + dy, tam - 0.13),
                        (x - dx, y - dy, tam - 0.13),
                    ]
                )
                caras.append((q, q + 1, q + 2, q + 3))
                u0 = (512 * (k % 4) + 8) / 2048
                u1 = u0 + 496 / 2048
                v1 = 1 - (512 * (k // 4) + 8) / 1536
                v0 = v1 - 496 / 1536
                uvs.extend([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        m = bpy.data.meshes.new("Copas y troncos")
        m.from_pydata(vertices, [], caras)
        m.materials.append(mat)
        uv = m.uv_layers.new(name="Atlas de follaje")
        uv.data.foreach_set("uv", np.array(uvs, dtype=np.float32).ravel())
        m.update()
        o = bpy.data.objects.new(f"Arbolado {ix} {iy}", m)
        c.objects.link(o)
        o["vegetacion"] = True


def fibra_coche(coleccion, material):
    mat = material("Carbón")
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    for nombre, canal in (
        ("fibra-twill.png", "Base Color"),
        ("fibra-normal.png", "Normal"),
    ):
        img = bpy.data.images.load(str(Path(__file__).parent / "texturas" / nombre))
        nodo = nt.nodes.new("ShaderNodeTexImage")
        nodo.image = img
        if canal == "Normal":
            img.colorspace_settings.name = "Non-Color"
            normal = nt.nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value = 0.23
            nt.links.new(nodo.outputs[0], normal.inputs["Color"])
            nt.links.new(normal.outputs[0], bsdf.inputs[canal])
        else:
            nt.links.new(nodo.outputs[0], bsdf.inputs[canal])
        img.pack()
    bsdf.inputs["Metallic"].default_value = 0.23
    bsdf.inputs["Roughness"].default_value = 0.38
    bsdf.inputs["Coat Weight"].default_value = 0.32
    bsdf.inputs["Coat Roughness"].default_value = 0.26
    for obj in coleccion.objects:
        if obj.type != "MESH" or mat not in obj.data.materials[:]:
            continue
        m = obj.data
        uv = m.uv_layers.active or m.uv_layers.new(name="Trama a escala")
        for cara in m.polygons:
            if m.materials[cara.material_index] != mat:
                continue
            eje = max(range(3), key=lambda d: abs(cara.normal[d]))
            a, b = ((1, 2), (0, 2), (0, 1))[eje]
            for idx in cara.loop_indices:
                p = m.vertices[m.loops[idx].vertex_index].co
                uv.data[idx].uv = (p[a] / 0.11, p[b] / 0.11)


def superficies_escaneadas(material):
    fuentes = {
        "Asfalto": ("asphalt_track", 3.6, 0.42),
        "Sombra": ("asphalt_pit_lane", 4.0, 0.36),
        "Césped": ("grass_ground", 4.5, 0.68),
        "Grava": ("gravel_floor", 2.4, 0.76),
    }
    escalas = {}
    for nombre, (fuente, metros, fuerza) in fuentes.items():
        m = material(nombre)
        escalas[m.name] = metros
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        for nodo in list(nt.nodes):
            if nodo != bsdf and nodo.type != "OUTPUT_MATERIAL":
                nt.nodes.remove(nodo)

        def textura(canal):
            ruta = Path(__file__).parent / "texturas" / f"{fuente}_{canal}.jpg"
            anterior = bpy.data.images.get(ruta.name)
            img = bpy.data.images.load(str(ruta))
            if anterior:
                anterior.user_remap(img)
                bpy.data.images.remove(anterior)
            img.name = ruta.name
            if canal != "Diffuse":
                img.colorspace_settings.name = "Non-Color"
            img.pack()
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.label = f"Poly Haven · {fuente} · {canal}"
            tex.image = img
            return tex.outputs["Color"]

        nt.links.new(textura("Diffuse"), bsdf.inputs["Base Color"])
        normal = nt.nodes.new("ShaderNodeNormalMap")
        normal.inputs["Strength"].default_value = fuerza
        nt.links.new(textura("nor_gl"), normal.inputs["Color"])
        nt.links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
        canales = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(textura("arm"), canales.inputs["Color"])
        nt.links.new(canales.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(canales.outputs["Blue"], bsdf.inputs["Metallic"])

    for obj in bpy.context.scene.objects:
        if obj.type != "MESH" or not any(
            m and m.name in escalas for m in obj.data.materials
        ):
            continue
        malla = obj.data
        uv = malla.uv_layers.active or malla.uv_layers.new(name="Metros")
        # Cada cara respeta la escala física de su propio material en mallas mixtas.
        for cara in malla.polygons:
            metros = escalas.get(malla.materials[cara.material_index].name)
            if metros is None:
                continue
            for idx in cara.loop_indices:
                p = obj.matrix_world @ malla.vertices[malla.loops[idx].vertex_index].co
                uv.data[idx].uv = (p.x / metros, p.y / metros)


def superficies(material):
    # Texturas periódicas empaquetadas en el .blend y en el GLB. UV en metros.
    rng = np.random.default_rng(9590)
    n = 256
    for nombre, color, metros, grano in [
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


def preparar_circuito_ligero(c):
    """Agrupa el mobiliario por zona y hornea su iluminación difusa para GPU por software."""
    luz = Vector((-0.43, -0.34, 0.84)).normalized()
    zonas = {}
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH":
            continue
        if (
            o.get("solo_panorama")
            or o.get("alambrada")
            or o.name in ("Terreno", "Basamento del parque")
        ):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        m = o.data
        if (
            o.get("gesto_box")
            or o.get("vegetacion")
            or o.get("senal_luminosa")
            or any(t and "publico" in t for t in m.materials)
        ):
            continue
        if o.name.startswith(("Sector_", "Carril_Pits", "Escapatorias de grava")):
            continue
        aereo = int(
            o.name.startswith(
                (
                    "Muro de boxes",
                    "Pianos estriados",
                    "Cajones",
                    "Bandera a cuadros",
                    "Biondas",
                    "Puentes y semáforo",
                    "Carteles de frenada",
                    "Calle de trabajo",
                )
            )
        )
        world = o.matrix_world
        normal = world.to_3x3().inverted_safe().transposed()
        puntos = [world @ v.co for v in m.vertices]
        paleta = [t.diffuse_color[:3] if t else (0.2, 0.2, 0.2) for t in m.materials]
        tinta = m.color_attributes.active_color
        for f in m.polygons:
            ids = tuple(f.vertices)
            if len(ids) < 3:
                continue
            x, y, _ = puntos[ids[0]]
            clave = (math.floor(x / 125), math.floor(y / 125), aereo)
            if clave not in zonas:
                zonas[clave] = ([], [], [], {})
            verts, caras, colores, indices = zonas[clave]
            n = (normal @ f.normal).normalized()
            sol = 0.68 + 0.38 * max(n.dot(luz), 0) + 0.10 * max(n.z, 0)
            cara = []
            for j, idv in enumerate(ids):
                p = puntos[idv]
                color = (
                    tinta.data[
                        idv if tinta.domain == "POINT" else f.loop_start + j
                    ].color[:3]
                    if tinta is not None
                    else (paleta[f.material_index] if paleta else (0.3, 0.3, 0.3))
                )
                rgb = tuple(round(min(1, v * sol), 3) for v in color)
                k = (round(p.x, 3), round(p.y, 3), round(p.z, 3), *rgb)
                idx = indices.get(k)
                if idx is None:
                    idx = len(verts)
                    indices[k] = idx
                    verts.append(tuple(p))
                    colores.extend((*rgb, 1))
                cara.append(idx)
            caras.append(cara)
        bpy.data.objects.remove(o, do_unlink=True)
    mat = bpy.data.materials.new("Acabado difuso del parque")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    vert = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    vert.layer_name = "Tinte"
    mat.node_tree.links.new(vert.outputs[0], bsdf.inputs["Base Color"])
    for (x, y, aereo), (vertices, caras, colores, _) in zonas.items():
        m = bpy.data.meshes.new("Mobiliario")
        m.from_pydata(vertices, [], caras)
        m.materials.append(mat)
        t = m.color_attributes.new(name="Tinte", type="BYTE_COLOR", domain="POINT")
        t.data.foreach_set("color", np.asarray(colores, dtype=np.float32))
        m.color_attributes.active_color = t
        o = bpy.data.objects.new(f"Mobiliario {x} {y} {aereo}", m)
        c.objects.link(o)
        o["detalle_aereo"] = bool(aereo)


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
