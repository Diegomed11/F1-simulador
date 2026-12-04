# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Reconstruye los materiales distribuidos con Monza desde AGEA y Poly Haven."""

import argparse
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
MATERIALES = ROOT / "assets/blender/texturas"
PUBLICO = ROOT / "web/public/models/parque"
SERVICIO = "https://geoportale.agea.gov.it/image/rest/services/AgEA/Ortofoto_AgEA_2024/ImageServer"
X0, Y0 = 68910, 46820
# Ortofoto Web Mercator, píxeles z17 desde (X0, Y0), frente a (X,Z) de glTF, en metros.
AFIN = [
    [1.18586450, -0.00448280505, 2029.00025],
    [0.00249748364, 1.19286150, 2062.93489],
]
TEJADOS = [
    ([(1355, 2372), (1393, 2376), (1383, 2489), (1345, 2485)], 15),
    ([(1344, 2492), (1377, 2495), (1350, 2790), (1318, 2788)], 13),
    ([(1267, 2467), (1285, 2469), (1259, 2733), (1238, 2730)], 12),
    ([(1287, 2262), (1315, 2265), (1305, 2353), (1279, 2351)], 10),
    ([(1364, 2265), (1379, 2266), (1371, 2352), (1355, 2351)], 8),
    ([(1225, 2823), (1258, 2827), (1241, 2990), (1209, 2987)], 10),
]


def leer(url):
    for intento in range(3):
        try:
            with urlopen(
                Request(
                    url, headers={"User-Agent": "PitWall Monza educational simulator"}
                ),
                timeout=35,
            ) as r:
                return r.read()
        except OSError:
            if intento == 2:
                raise
            time.sleep(2**intento)


def tesela(cache, z, x, y):
    ruta = cache / f"{z}-{x}-{y}.jpg"
    if ruta.exists():
        return Image.open(ruta).convert("RGB")
    datos = leer(f"{SERVICIO}/tile/{z}/{y}/{x}")
    imagen = Image.open(BytesIO(datos)).convert("RGB")
    if imagen.size != (256, 256):
        raise ValueError(f"Tesela AGEA inesperada: {ruta.name}")
    ruta.write_bytes(datos)
    return imagen


def mosaico(cache, nivel, x, y, w, h):
    im = Image.new("RGB", (256 * w, 256 * h))
    indices = [(i, j) for j in range(h) for i in range(w)]

    def preparar(ij):
        i, j = ij
        return tesela(cache, nivel, x + i, y + j)

    with ThreadPoolExecutor(5) as pool:
        for (i, j), pieza in zip(indices, pool.map(preparar, indices)):
            im.paste(pieza, (256 * i, 256 * j))
    return im


def parque(cache):
    im = mosaico(cache, 17, X0, Y0, 14, 16)
    im.save(MATERIALES / "parque_2024.jpg", quality=88, subsampling=0, optimize=True)
    im.resize((1792, 2048), Image.Resampling.LANCZOS).save(
        PUBLICO / "parque.webp", quality=89, method=6
    )
    im.resize((672, 768), Image.Resampling.LANCZOS).save(
        PUBLICO / "parque-inicial.webp", quality=77, method=6
    )
    # La rugosidad de la luminancia separa las copas de campos y calles.
    # Se protege explícitamente la pista y el pit lane a nivel del suelo.
    mini = im.resize((896, 1024), Image.Resampling.BOX)
    r, g, b = np.moveaxis(np.asarray(mini, dtype=float) / 255, 2, 0)
    l = (r + 2 * g + b) / 4
    textura = np.sqrt(
        np.maximum(0, gaussian_filter(l * l, 2) - gaussian_filter(l, 2) ** 2)
    )
    bosque = (
        np.clip((g - b - 0.035) * 13, 0, 1)
        * np.clip((0.43 - l) * 8, 0, 1)
        * np.clip((textura - 0.018) * 23, 0, 1)
    )
    mascara = Image.new("L", mini.size, 255)
    trazar = ImageDraw.Draw(mascara)
    guias = json.loads(
        (ROOT / "web/public/models/guias_monza.json").read_text(encoding="utf8")
    )
    for guia in guias:
        if "puntos_gltf" not in guia["datos"]:
            continue
        puntos = np.array(guia["datos"]["puntos_gltf"]).reshape(-1, 3)
        xy = (
            np.column_stack((puntos[:, 0], puntos[:, 2], np.ones(len(puntos))))
            @ np.array(AFIN).T
        ) / 4
        trazar.line([tuple(p) for p in xy], 0, width=7)
    for poly, _ in TEJADOS:
        trazar.polygon([(x / 4, y / 4) for x, y in poly], fill=0)
    h = (
        gaussian_filter(bosque, 1.35)
        * (15 + 6 * np.clip(l / 0.4, 0, 1))
        * (np.asarray(mascara) / 255)
    )
    Image.fromarray(np.uint8(np.clip(h * 10, 0, 255))).resize(
        (449, 513), Image.Resampling.BILINEAR
    ).save(MATERIALES / "dosel.png")
    info = dict(
        ancho=im.width,
        alto=im.height,
        afin=AFIN,
        tejados=TEJADOS,
        credito="Ortofoto © AGEA · vuelo 2024 · CC BY 4.0. Recorte, registro y relieve por PitWall.",
    )
    (PUBLICO / "registro.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def superficies(cache):
    for nombre in ("asphalt_track", "asphalt_pit_lane", "grass_ground", "gravel_floor"):
        ficha = json.loads(leer(f"https://api.polyhaven.com/files/{nombre}"))
        for canal in ("Diffuse", "nor_gl", "arm"):
            reg = ficha[canal]["1k"]["jpg"]
            archivo = cache / (nombre + "_" + canal + ".jpg")
            datos = archivo.read_bytes() if archivo.exists() else leer(reg["url"])
            if hashlib.md5(datos).hexdigest() != reg["md5"]:
                raise ValueError(f"Archivo incompleto: {archivo.name}")
            archivo.write_bytes(datos)
            im = Image.open(BytesIO(datos)).convert("RGB")
            if canal == "Diffuse" and nombre == "asphalt_track":
                rgb = np.asarray(im, dtype=np.float32)
                l = rgb.mean(axis=2, keepdims=True)
                im = Image.fromarray(
                    np.uint8(np.clip(l * 1.20 + 19 + (rgb - l) * 0.22, 0, 255))
                )
            if canal == "Diffuse" and nombre == "grass_ground":
                im = Image.fromarray(
                    np.uint8(np.clip(np.asarray(im) * [0.74, 1.04, 0.81], 0, 255))
                )
            if canal == "arm":
                # El asfalto, la grava y el césped son dieléctricos.
                ao, rugosidad, _ = im.split()
                im = Image.merge("RGB", (ao, rugosidad, Image.new("L", im.size, 0)))
            im.save(MATERIALES / archivo.name, quality=86, subsampling=0, optimize=True)


def detalle(cache):
    guias = json.loads(
        (ROOT / "web/public/models/guias_monza.json").read_text(encoding="utf8")
    )
    puntos = np.vstack(
        [
            np.array(g["datos"]["puntos_gltf"]).reshape(-1, 3)
            for g in guias
            if "puntos_gltf" in g["datos"]
        ]
    )
    xy = (
        np.column_stack((puntos[:, 0], puntos[:, 2], np.ones(len(puntos))))
        @ np.array(AFIN).T
    )
    disponibles = []
    for j in range(8):
        for i in range(7):
            # El primer plano se distribuye sólo en las parcelas que lindan con la pista.
            dist = np.maximum(
                np.abs(xy - np.array([(i + 0.5) * 512, (j + 0.5) * 512])) - 256, 0
            )
            if np.min(np.linalg.norm(dist, axis=1)) > 165:
                continue
            im = mosaico(cache, 18, 2 * X0 + 4 * i, 2 * Y0 + 4 * j, 4, 4)
            im.save(PUBLICO / f"detalle-{i}-{j}.webp", quality=88, method=5)
            disponibles.append([i, j])
    (PUBLICO / "detalle.json").write_text(
        json.dumps(disponibles) + "\n", encoding="utf8"
    )


def microdetalle():
    """Un canal por superficie, centrado en gris para modular el color del vuelo AGEA."""
    canales = []
    for superficie in ("grass_ground", "gravel_floor", "asphalt_pit_lane"):
        im = Image.open(MATERIALES / f"{superficie}_Diffuse.jpg").convert("L")
        luz = np.asarray(
            im.resize((512, 512), Image.Resampling.LANCZOS), dtype=np.float32
        )
        banda = luz - gaussian_filter(luz, 15, mode="wrap")
        intensidad = np.clip(banda / max(1, np.std(banda)), -2.7, 2.7)
        canales.append(Image.fromarray(np.uint8(128 + 42 * intensidad)))
    Image.merge("RGB", canales).save(PUBLICO / "suelo-detalle.png", optimize=True)
    # Paño repetible de malla romboidal, con sombra del alambre y un canto galvanizado.
    n = 1024
    paño = Image.new("RGBA", (n, n), (125, 135, 135, 0))
    trazos = ImageDraw.Draw(paño)
    for k in range(-5, 9):
        for pendiente in (-1, 1):
            y = k * n // 2
            for delta, ancho, color in (
                (2, 13, (48, 55, 54, 241)),
                (0, 8, (134, 145, 141, 250)),
                (-2, 3, (183, 189, 181, 244)),
            ):
                trazos.line(
                    ((0, y + delta), (n, y + n * pendiente + delta)),
                    fill=color,
                    width=ancho,
                )
    paño.resize((256, 256), Image.Resampling.LANCZOS).save(
        MATERIALES / "malla-romboidal.png", optimize=True
    )
    y, x = np.mgrid[:256, :256] / 16
    urdimbre = (np.floor(x) - np.floor(y)) % 4 < 2
    eje = np.where(urdimbre, x, y)
    hilo = np.where(urdimbre, y, x)
    lomo = np.sin(np.pi * (eje % 1)) ** 0.7
    veta = 0.5 + 0.5 * np.cos(2 * np.pi * eje * 7 + 0.25 * np.sin(hilo * np.pi))
    fibra = 20 + 14 * lomo + 3 * veta + 5 * urdimbre
    Image.fromarray(np.uint8(fibra[:, :, None] * [0.91, 0.97, 1.0])).save(
        MATERIALES / "fibra-twill.png"
    )
    ny, nx = np.gradient(lomo + 0.13 * veta)
    nx = -nx * 0.71
    ny = -ny * 0.71
    norma = np.sqrt(nx * nx + ny * ny + 1)
    normal = np.stack((nx / norma, ny / norma, 1 / norma), axis=2)
    Image.fromarray(np.uint8(127.5 * (normal + 1))).save(
        MATERIALES / "fibra-normal.png"
    )


def iluminacion():
    for nombre, destino in (
        ("kloofendal_48d_partly_cloudy_puresky", "cielo-seco"),
        ("overcast_soil_puresky", "cielo-lluvia"),
    ):
        reg = json.loads(leer(f"https://api.polyhaven.com/files/{nombre}"))["hdri"][
            "1k"
        ]["hdr"]
        datos = leer(reg["url"])
        if hashlib.md5(datos).hexdigest() != reg["md5"]:
            raise ValueError(f"HDR incompleto: {nombre}")
        (PUBLICO / (destino + ".hdr")).write_bytes(datos)


def ejemplares(cache):
    # Los modelos con fotogrametría sólo son necesarios para rehacer el atlas en Blender.
    for nombre in ("tree_small_02", "island_tree_02"):
        destino = cache / nombre
        reg = json.loads(leer(f"https://api.polyhaven.com/files/{nombre}"))["gltf"][
            "1k"
        ]["gltf"]

        def descargar(par):
            archivo, ficha = par
            ruta = destino / archivo
            ruta.parent.mkdir(parents=True, exist_ok=True)
            if (
                ruta.exists()
                and hashlib.md5(ruta.read_bytes()).hexdigest() == ficha["md5"]
            ):
                return
            datos = leer(ficha["url"])
            if hashlib.md5(datos).hexdigest() != ficha["md5"]:
                raise ValueError(f"Modelo incompleto: {archivo}")
            ruta.write_bytes(datos)

        with ThreadPoolExecutor(3) as pool:
            list(
                pool.map(descargar, [(nombre + ".gltf", reg), *reg["include"].items()])
            )


def atlas(cache):
    atlas = Image.new("RGBA", (2048, 1536))
    proporcion = []
    for i in range(12):
        especie = ("tree_small_02", "island_tree_02")[i // 6]
        im = Image.open(cache / f"{especie}-{i % 6}.png").convert("RGBA")
        caja = im.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox()
        im = im.crop(caja)
        proporcion.append(round(im.width / im.height, 4))
        im = im.resize((496, 496), Image.Resampling.LANCZOS)
        atlas.paste(im, ((i % 4) * 512 + 8, (i // 4) * 512 + 8))
    atlas.save(MATERIALES / "follaje.png", optimize=True)
    (MATERIALES / "follaje.json").write_text(
        json.dumps(proporcion) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument(
        "--parte",
        choices=(
            "todo",
            "parque",
            "superficies",
            "cielo",
            "arboles",
            "detalle",
            "atlas",
            "microdetalle",
        ),
        default="todo",
    )
    args = parser.parse_args()
    for d in (args.cache, MATERIALES, PUBLICO):
        d.mkdir(parents=True, exist_ok=True)
    if args.parte in ("todo", "parque"):
        parque(args.cache)
    if args.parte in ("todo", "superficies"):
        superficies(args.cache)
    if args.parte in ("todo", "superficies", "microdetalle"):
        microdetalle()
    if args.parte in ("todo", "cielo"):
        iluminacion()
    if args.parte in ("todo", "arboles"):
        ejemplares(args.cache)
    if args.parte in ("todo", "detalle"):
        detalle(args.cache)
    if args.parte == "atlas":
        atlas(args.cache)
