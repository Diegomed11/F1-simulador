"""Experimento de Monza 2024 con calibración y validación en pilotos distintos."""
import csv
from functools import lru_cache
from pathlib import Path

import numpy as np

DATOS = Path(__file__).with_name("datos") / "monza_2024.csv"


def factores(numero, duro, edad, piloto):
    # El efecto de piloto absorbe la diferencia media entre los dos coches de ajuste.
    return [1, numero - 1, int(duro), edad, piloto]


@lru_cache(maxsize=1)
def calibrar():
    with DATOS.open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    x, y, entradas, salidas, arranques = [], [], [], [], []
    observadas = {"LEC": [], "PIA": []}
    for fila in filas:
        n, edad = int(fila["vuelta"]), int(fila["edad"])
        piloto = fila["piloto"]
        duro = fila["compuesto"] == "HARD"
        sectores = [float(fila[k]) if fila[k] else None for k in ("s1", "s2", "s3")]
        carril = float(fila["carril_s"]) if fila["carril_s"] else None
        if piloto in observadas:
            observadas[piloto].append(dict(numero=n, sectores=sectores, tiempo=float(fila["tiempo_s"]),
                                           compuesto="Duro" if duro else "Medio", carril=carril))
            continue
        predictores = factores(n, duro, edad, int(piloto == "NOR"))
        if n == 1:
            arranques.append((predictores, sectores))
        elif carril:
            entradas.append((predictores, sectores))
        elif edad == 0:
            salidas.append((predictores, sectores))
        else:
            x.append(predictores)
            y.append(sectores)
    coef, _, rango, _ = np.linalg.lstsq(x, y, rcond=None)
    assert rango == len(x[0])

    def exceso(muestras):
        return np.median([s - np.asarray(v) @ coef for v, s in muestras], axis=0)

    return coef, exceso(entradas), exceso(salidas), exceso(arranques), observadas


def simular(paradas):
    coef, entrada, salida, arranque, _ = calibrar()
    ultima = 0
    vueltas = []
    for n in range(1, 54):
        edad = n - ultima - 1
        sectores = np.asarray(factores(n, ultima > 0, edad, .5)) @ coef
        if n == 1:
            sectores += arranque
        if ultima and edad == 0:
            sectores += salida
        if n in paradas:
            sectores += entrada
            ultima = n
        vueltas.append(sectores.tolist())
    return vueltas


def comparar_monza(una=15, primera=16, segunda=38):
    if not (1 <= una < 53 and 1 <= primera < segunda < 53):
        raise ValueError("Las paradas deben preceder la meta y estar en orden.")
    _, entrada, salida, _, observadas = calibrar()
    a, b = simular([una]), simular([primera, segunda])
    errores = {}
    for piloto, paradas in (("LEC", [15]), ("PIA", [16, 38])):
        referencia = simular(paradas)
        errores[piloto] = float(np.mean([abs(sum(s) - v["tiempo"])
                                        for s, v in zip(referencia, observadas[piloto], strict=True)]))
    return dict(una=a, dos=b, delta=float(np.sum(a) - np.sum(b)), observadas=observadas,
                coste_boxes=float(np.sum(entrada + salida)), error_vuelta=errores)
