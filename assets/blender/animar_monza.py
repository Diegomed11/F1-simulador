"""Hornea las 53 vueltas de la demostración seca en un .blend autónomo."""

import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
FPS = 24
COLORES = {
    "Ferrari": ("d83237", "f3de97"),
    "McLaren Mercedes": ("fa9124", "202c32"),
    "Red Bull Racing Honda RBPT": ("202e53", "f4c040"),
    "Mercedes": ("283e43", "45d6bd"),
    "Aston Martin Aramco Mercedes": ("216b59", "d2dc52"),
    "Alpine Renault": ("3262a5", "ed9fb7"),
    "Haas Ferrari": ("e1e0d7", "ce4147"),
    "RB Honda RBPT": ("4262cc", "e6e6dc"),
    "Williams Mercedes": ("3782c1", "122d55"),
    "Kick Sauber Ferrari": ("69c944", "26302b"),
}
GOMAS = {
    "MEDIUM": "ffd343",
    "HARD": "ecece5",
    "SOFT": "e74348",
    "INTERMEDIATE": "47c273",
}


def rgba(hexadecimal):
    return tuple(
        ((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / 3294.6
        for v in bytes.fromhex(hexadecimal)
    ) + (1,)


def tinte(base, nombre, hexadecimal):
    m = base.copy()
    m.name = nombre
    m.diffuse_color = rgba(hexadecimal)
    m.node_tree.nodes.get("Principled BSDF").inputs[
        "Base Color"
    ].default_value = m.diffuse_color
    return m


def curva(accion, obj, ruta, indice, pares):
    f = accion.fcurve_ensure_for_datablock(obj, data_path=ruta, index=indice)
    f.keyframe_points.add(len(pares))
    f.keyframe_points.foreach_set("co", [v for par in pares for v in par])
    codigo = (
        bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items["LINEAR"].value
    )
    f.keyframe_points.foreach_set("interpolation", [codigo] * len(pares))
    f.update()


def conectar(o, propiedad, indice, auto, variable, expresion):
    drv = o.driver_add(propiedad, indice).driver
    v = drv.variables.new()
    v.name = variable
    v.targets[0].id = auto
    v.targets[0].data_path = f'["{variable}"]'
    drv.expression = expresion


def obtener_muestras():
    python = ROOT / (
        ".venv/Scripts/python.exe" if sys.platform == "win32" else ".venv/bin/python"
    )
    with tempfile.TemporaryDirectory() as td:
        fuente = Path(td) / "carrera.json"
        muestras = Path(td) / "trayectorias.json"
        with fuente.open("w", encoding="utf-8") as salida:
            subprocess.run(
                [
                    str(python),
                    "-c",
                    "import json; from backend.pitwall.competicion import correr; print(json.dumps(correr(piloto='SAI',semilla=2024)))",
                ],
                cwd=ROOT,
                stdout=salida,
                check=True,
            )
        subprocess.run(
            [
                shutil.which("node") or "node",
                str(ROOT / "web/scripts/hornear-monza.mts"),
                str(fuente),
                str(muestras),
            ],
            cwd=ROOT / "web",
            check=True,
        )
        return json.loads(muestras.read_text(encoding="utf-8")), json.loads(
            fuente.read_text(encoding="utf-8")
        )


def animar():
    scene = bpy.context.scene
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
    if not bpy.data.objects.get("Ruta_S1"):
        raise RuntimeError("Abrir el .blend de Monza antes de hornear la carrera.")
    muestras, carrera = obtener_muestras()
    with bpy.data.libraries.load(
        str(ROOT / "assets/blender/monoplaza.blend"), link=False
    ) as (src, dst):
        dst.objects = [nombre for nombre in src.objects if nombre != "Vista general"]
    piezas = [p for p in dst.objects if p and p.type == "MESH"]
    ruedas = {}
    for p in piezas:
        if p.name.startswith(("Delantera", "Trasera")):
            y = 1.53 if p.name.startswith("Delantera") else -1.63
            centro = Vector((-0.8 if "izquierda" in p.name else 0.8, y, 0.365))
            p.data.transform(Matrix.Translation(-centro))
            ruedas[p.name] = centro
    raiz = bpy.data.collections.new("Carrera · Monza 2024")
    scene.collection.children.link(raiz)
    frame = lambda ms: 1 + ms * FPS / 1000
    for f in muestras["coches"]:
        codigo = f["piloto"]
        c = bpy.data.collections.new(f"#{f['dorsal']} · {codigo}")
        raiz.children.link(c)
        auto = bpy.data.objects.new("Auto_" + codigo, None)
        c.objects.link(auto)
        auto.empty_display_size = 0.15
        auto["equipo"] = f["equipo"]
        auto["dorsal"] = f["dorsal"]
        auto["metros"] = 0.0
        auto["direccion"] = 0.0
        auto["elevacion"] = 0.0
        auto["extraccion"] = 0.0
        colores = COLORES[f["equipo"]]
        materiales = {}
        for pieza in piezas:
            o = pieza.copy()
            o.name = codigo + " · " + pieza.name
            c.objects.link(o)
            o.parent = auto
            if pieza.name in ruedas:
                o.location = ruedas[pieza.name]
                conectar(o, "rotation_euler", 0, auto, "metros", "-metros / 0.365")
                if pieza.name.startswith("Delantera"):
                    conectar(o, "rotation_euler", 2, auto, "direccion", "direccion")
                lado = -1 if "izquierda" in pieza.name else 1
                conectar(
                    o,
                    "location",
                    0,
                    auto,
                    "extraccion",
                    f"{lado}*(0.8+0.52*extraccion)",
                )
            for slot in o.material_slots:
                mat = slot.material
                if not mat:
                    continue
                nombre = mat.name.split(" · ")[-1].split(".")[0]
                if nombre not in ("Carrocería", "Acento", "Casco", "Goma"):
                    continue
                if nombre not in materiales:
                    tono = {
                        "Carrocería": colores[0],
                        "Acento": colores[1],
                        "Casco": "ecc64d" if f["dorsal"] % 2 else "82cad2",
                        "Goma": "ffd343",
                    }[nombre]
                    materiales[nombre] = tinte(mat, codigo + " · " + nombre, tono)
                slot.link = "OBJECT"
                slot.material = materiales[nombre]
        dorsal = bpy.data.curves.new("Número " + codigo, "FONT")
        dorsal.body = str(f["dorsal"])
        dorsal.align_x = "CENTER"
        dorsal.size = 0.27
        o = bpy.data.objects.new("Dorsal " + codigo, dorsal)
        c.objects.link(o)
        o.parent = auto
        o.location = (0, 1.06, 0.677)
        o.rotation_euler = (math.radians(-8), 0, 0)
        k = f["claves"]
        if not k:
            auto.scale = (0, 0, 0)
            continue
        accion = bpy.data.actions.new(codigo + " · reloj por sector")
        auto.animation_data_create().action = accion
        for i in range(3):
            curva(accion, auto, "location", i, [(frame(x[0]), x[i + 1]) for x in k])
        curva(accion, auto, "rotation_euler", 2, [(frame(x[0]), x[4]) for x in k])
        curva(accion, auto, '["metros"]', 0, [(frame(x[0]), x[5]) for x in k])
        curva(accion, auto, '["direccion"]', 0, [(frame(x[0]), x[6]) for x in k])
        for prop in ("extraccion", "elevacion"):
            puntos = [(1, 0)]
            for a, b in f["servicios"]:
                for j in range(41):
                    t = j / 40

                    def suave(v):
                        v = min(1, max(0, v))
                        return v * v * (3 - 2 * v)

                    v = (
                        suave(t / 0.16) * suave((1 - t) / 0.19)
                        if prop == "elevacion"
                        else suave((t - 0.2) / 0.18) * suave((0.8 - t) / 0.19)
                    )
                    puntos.append((frame(a + (b - a) * t), v))
            curva(accion, auto, '["' + prop + '"]', 0, puntos)
        if f["servicios"]:
            # La elevación se suma a la altura de rodadura sin alterar los cruces.
            for o in list(auto.children):
                if o.type not in ("MESH", "FONT"):
                    continue
                conectar(
                    o,
                    "location",
                    2,
                    auto,
                    "elevacion",
                    f"{o.location.z}+.105*elevacion",
                )
        fin = frame(k[-1][0])
        for i in range(3):
            curva(accion, auto, "scale", i, [(1, 1), (fin, 1), (fin + 0.01, 0)])
        for tiempo, g in f["gomas"]:
            m = materiales["Goma"]
            m.diffuse_color = rgba(GOMAS[g])
            m.keyframe_insert("diffuse_color", frame=frame(tiempo))
            base = m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"]
            base.default_value = m.diffuse_color
            base.keyframe_insert("default_value", frame=frame(tiempo))
        if codigo == "SAI":
            cam = bpy.data.cameras.new("Cámara embarcada externa")
            cam.lens = 36
            cam.clip_end = 3000
            obj = bpy.data.objects.new("Seguir a Sainz", cam)
            c.objects.link(obj)
            obj.parent = auto
            obj.location = (3.8, -14, 5.9)
            obj.rotation_euler = (
                (Vector((0, 9, 0.65)) - obj.location)
                .to_track_quat("-Z", "Y")
                .to_euler()
            )
            scene.camera = obj
            scene.timeline_markers.new("Salida", frame=1).camera = obj

            def camara(nombre, pos):
                cam = bpy.data.cameras.new(nombre)
                cam.lens = 34
                toma = bpy.data.objects.new(nombre, cam)
                c.objects.link(toma)
                toma.location = pos
                mira = toma.constraints.new("TRACK_TO")
                mira.target = auto
                mira.track_axis = "TRACK_NEGATIVE_Z"
                mira.up_axis = "UP_Y"
                return toma

            x = min(k, key=lambda x: abs(x[0] - 11000))
            exterior = camara(
                "Tribuna · primera frenada",
                (x[1] + 13 * math.cos(x[4]), x[2] + 13 * math.sin(x[4]), 4.5),
            )
            scene.timeline_markers.new(
                "Primera frenada", frame=round(frame(8500))
            ).camera = exterior
            scene.timeline_markers.new(
                "Persecución", frame=round(frame(14500))
            ).camera = obj
            for a, b in f["servicios"]:
                x = min(k, key=lambda x: abs(x[0] - (a + b) / 2))
                g = x[4]
                toma = camara(
                    "Pit lane · servicio",
                    (
                        x[1] - 5 * math.cos(g) - 3.3 * math.sin(g),
                        x[2] - 5 * math.sin(g) + 3.3 * math.cos(g),
                        2.2,
                    ),
                )
                scene.timeline_markers.new(
                    "Entrada al box", frame=round(frame(a - 1700))
                ).camera = toma
                scene.timeline_markers.new(
                    "Salida del box", frame=round(frame(b + 1300))
                ).camera = obj
            scene.timeline_markers.new(
                "Meta de Sainz", frame=math.ceil(fin) + 1
            ).camera = bpy.data.objects["Vista general"]
    for o in scene.objects:
        rol = o.get("gesto_box")
        if rol not in ("pistola", "gato"):
            continue
        accion = bpy.data.actions.new(o.name + " · servicio")
        o.animation_data_create().action = accion
        lado = o["lado_box"]
        inicial = o.location.copy()
        g = o.rotation_euler.z
        eventos = sorted(
            (a, b)
            for f in muestras["coches"]
            if f["equipo"] == o["equipo_box"]
            for a, b in f["servicios"]
        )
        canales = (
            [("rotation_euler", 1, -lado * 0.42)]
            if rol == "pistola"
            else [
                ("location", 0, lado * 0.24 * math.sin(g)),
                ("location", 1, -lado * 0.24 * math.cos(g)),
            ]
        )
        for ruta, ind, amp in canales:
            v = inicial[ind] if ruta == "location" else 0
            pares = [(1, v)]
            for a, b in eventos:
                for j in range(21):
                    t = j / 20

                    def suave(x):
                        x = max(0, min(1, x))
                        return x * x * (3 - 2 * x)

                    pares.append(
                        (
                            frame(a + (b - a) * t),
                            v + amp * suave(t / 0.16) * suave((1 - t) / 0.19),
                        )
                    )
            curva(accion, o, ruta, ind, pares)
    scene.render.fps = FPS
    scene.render.fps_base = 1
    scene.frame_start = 1
    scene.frame_end = math.ceil(frame(muestras["fin"]))
    scene.sync_mode = "FRAME_DROP"
    scene.frame_set(1)
    for d in carrera["decisiones"]:
        if d["piloto"] == "SAI" and d["montar"]:
            scene.timeline_markers.new(
                f"SAI · Orden V{d['vuelta']} · {d['montar']}",
                frame=round(frame(d["reloj_ms"])),
            )
    for x in carrera["cruces"]:
        if x["piloto"] == "SAI" and x["contexto"] == "entrada_pits":
            scene.timeline_markers.new(
                "SAI · Carril de pits", frame=round(frame(x["reloj_ms"]))
            )
    scene["semilla"] = 2024
    scene["escenario"] = "Seco · SAI · Plan A"
    scene["duracion_ms"] = muestras["fin"]
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(
        filepath=str(ROOT / "assets/blender/carrera_monza.blend"), compress=True
    )


if __name__ == "__main__":
    animar()
