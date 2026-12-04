"""Renderiza tomas reales de carrera_monza.blend en el orden de montaje, a 24 fps."""

import argparse
import sys
from pathlib import Path

import bpy

parser = argparse.ArgumentParser()
parser.add_argument("--salida", required=True, type=Path)
parser.add_argument("--muestras", type=int, default=40)
parser.add_argument("--ancho", type=int, default=1440)
parser.add_argument("--previsualizar", action="store_true")
argumentos = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
args = parser.parse_args(argumentos)
args.salida.mkdir(parents=True, exist_ok=True)
escena = bpy.context.scene
marcas = {m.name: m.frame for m in escena.timeline_markers}
entrada = marcas["Entrada al box"]
salida = marcas["Salida del box"]


def toma(marca, desde, cuadros):
    primero = marcas[marca] + desde
    return range(primero, primero + cuadros)


tomas = [
    toma("Salida", 12, 76),
    toma("Primera frenada", 15, 55),
    toma("Detalle del monoplaza", 9, 62),
    toma("Óvalo histórico", 8, 79),
    range(entrada + 12, min(salida, entrada + 147)),
]
escena.render.engine = "CYCLES"
escena.cycles.samples = max(1, args.muestras)
escena.cycles.use_denoising = True
escena.render.use_persistent_data = True
preferencias = bpy.context.preferences.addons["cycles"].preferences
for motor in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
    try:
        preferencias.compute_device_type = motor
        preferencias.refresh_devices()
    except (TypeError, RuntimeError):
        continue
    if any(d.type == motor for d in preferencias.devices):
        for d in preferencias.devices:
            d.use = d.type == motor
        escena.cycles.device = "GPU"
        print("Dispositivo", motor, flush=True)
        break
escena.render.resolution_x = args.ancho
escena.render.resolution_y = round(args.ancho * 9 / 16)
escena.render.resolution_percentage = 100
escena.render.use_motion_blur = True
escena.render.motion_blur_shutter = 0.30
escena.render.image_settings.file_format = "PNG"
escena.render.image_settings.color_mode = "RGB"
escena.render.image_settings.compression = 15
indice = 0
for j, t in enumerate(tomas):
    recorte = [t[len(t) // 2]] if args.previsualizar else t
    for frame in recorte:
        archivo = args.salida / f"{indice:05}.png"
        if not archivo.exists():
            escena.frame_set(frame)
            escena.render.filepath = str(archivo.resolve())
            bpy.ops.render.render(write_still=True)
        indice += 1
    print("Toma", j + 1, "lista", indice, "fotogramas", flush=True)
