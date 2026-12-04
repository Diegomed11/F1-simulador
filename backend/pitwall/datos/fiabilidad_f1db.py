# /// script
# dependencies = ["PyYAML==6.0.4"]
# ///
"""Genera el conjunto de calibración 2024 hasta Países Bajos inclusive."""

import csv
import argparse
import sys
from collections import defaultdict
from math import sqrt
from pathlib import Path
from urllib.request import urlopen

import yaml

REVISION = "39e0fdecb216a5104e3ebaa58ad51acb57509784"
BASE = f"https://raw.githubusercontent.com/f1db/f1db/{REVISION}/src/data/seasons/2024/races"
RONDAS = (
    "01-bahrain",
    "02-saudi-arabia",
    "03-australia",
    "04-japan",
    "05-china",
    "06-miami",
    "07-emilia-romagna",
    "08-monaco",
    "09-canada",
    "10-spain",
    "11-austria",
    "12-great-britain",
    "13-hungary",
    "14-belgium",
    "15-netherlands",
)
DESTINO = Path(__file__).with_name("fiabilidad_2024")
MECANICAS = {
    "Engine",
    "Power unit",
    "Brakes",
    "Gearbox",
    "Hydraulics",
    "Water leak",
    "Overheating",
    "Clutch",
    "Turbo",
}
ACCIDENTES = {"Accident", "Accident damage", "Collision", "Collision damage"}


def clasificar(posicion, causa):
    if posicion == "DNS":
        return "sin_salida"
    if causa in MECANICAS:
        return "averia"
    if causa in ACCIDENTES or causa == "Spun off":
        return "accidente"
    if causa == "Puncture":
        return "neumatico"
    if posicion == "DSQ":
        return "descalificacion"
    if causa in ("Withdrew", "Received outside assistance") or (
        posicion == "DNF" and not causa
    ):
        return "causa_indeterminada"
    if causa is None and isinstance(posicion, int):
        return "meta"
    raise ValueError(f"Revisar categoría de F1DB: {posicion}, {causa}")


def resumen(equipo, filas):
    vueltas = sum(f["vueltas_completadas"] or 0 for f in filas)
    fallas = sum(f["categoria"] == "averia" for f in filas)
    n = vueltas + fallas
    p = fallas / n
    # Intervalo de Wilson bajo el supuesto de ensayos Bernoulli por vuelta.
    z = 1.959964
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    margen = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return dict(
        equipo=equipo,
        salidas=sum(f["categoria"] != "sin_salida" for f in filas),
        vueltas_completadas=vueltas,
        fallas_mecanicas=fallas,
        vueltas_en_riesgo=n,
        p_por_vuelta=f"{p:.9f}",
        ic95_inferior=f"{max(0, centro - margen):.9f}",
        ic95_superior=f"{min(1, centro + margen):.9f}",
    )


def guardar(nombre, filas):
    with (DESTINO / nombre).open("w", newline="", encoding="utf-8") as f:
        salida = csv.DictWriter(f, fieldnames=filas[0], lineterminator="\n")
        salida.writeheader()
        salida.writerows(filas)


def participaciones(rondas, permitir_dsq_sin_vueltas=False):
    participantes = []
    for ronda in rondas:
        with urlopen(f"{BASE}/{ronda}/race-results.yml", timeout=40) as respuesta:
            datos = yaml.safe_load(respuesta)
        if len({r["driverId"] for r in datos}) != len(datos):
            raise ValueError(f"Duplicado en {ronda}")
        for r in datos:
            categoria = clasificar(r["position"], r["reasonRetired"])
            vueltas = r["laps"]
            dsq_sin_distancia = (
                permitir_dsq_sin_vueltas
                and categoria == "descalificacion"
                and vueltas is None
            )
            if (
                not dsq_sin_distancia
                and categoria != "sin_salida"
                and (not isinstance(vueltas, int) or vueltas < 0)
            ):
                raise ValueError(f"Exposición desconocida en {ronda}: {r['driverId']}")
            if categoria == "sin_salida" and vueltas not in (None, 0):
                raise ValueError(f"DNS con vueltas en {ronda}")
            fila = dict(
                gp=ronda,
                piloto=r["driverId"],
                equipo=r["constructorId"],
                fabricante_motor=r["engineManufacturerId"],
                posicion_f1db=r["position"],
                vueltas_completadas=vueltas,
                causa_f1db=r["reasonRetired"],
                categoria=categoria,
            )
            participantes.append(fila)
    return participantes


def generar():
    participantes = participaciones(RONDAS)
    equipos = defaultdict(list)
    for fila in participantes:
        equipos[fila["equipo"]].append(fila)
    tabla = [resumen(equipo, equipos[equipo]) for equipo in sorted(equipos)]
    tabla.append(resumen("TOTAL", participantes))
    DESTINO.mkdir(exist_ok=True)
    guardar("participaciones.csv", participantes)
    guardar("por_equipo.csv", tabla)


def validar():
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from backend.pitwall.fiabilidad import estimar_inscripciones

    with (DESTINO / "participaciones.csv").open(encoding="utf-8") as f:
        antes = list(csv.DictReader(f))
    rondas = (
        "16-italy",
        "17-azerbaijan",
        "18-singapore",
        "19-united-states",
        "20-mexico",
        "21-sao-paulo",
        "22-las-vegas",
        "23-qatar",
        "24-abu-dhabi",
    )
    datos = participaciones(rondas, permitir_dsq_sin_vueltas=True)
    claves = {(r["equipo"], r["piloto"]) for r in datos}
    tasas = estimar_inscripciones({k: k for k in claves}, antes)
    resumen = []
    for r in datos:
        n = (r["vueltas_completadas"] or 0) + int(r["categoria"] == "averia")
        desconocida = (
            r["categoria"] == "descalificacion" and r["vueltas_completadas"] is None
        )
        p = tasas[r["equipo"], r["piloto"]]["p_averia_estimada"]
        resumen.append(
            dict(
                gp=r["gp"],
                equipo=r["equipo"],
                piloto=r["piloto"],
                causa=r["causa_f1db"],
                exposicion=None if desconocida else n,
                averia=int(r["categoria"] == "averia"),
                p_pre_monza=round(p, 10),
                averias_esperadas=None if desconocida else round(n * p, 9),
            )
        )
    guardar("validacion_r16_24.csv", resumen)
    for gp in rondas:
        filas = [r for r in resumen if r["gp"] == gp]
        print(
            gp,
            sum(r["averia"] for r in filas),
            round(sum(r["averias_esperadas"] or 0 for r in filas), 3),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validar", action="store_true")
    if parser.parse_args().validar:
        validar()
    else:
        generar()
