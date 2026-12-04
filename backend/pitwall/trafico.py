"""Modelo de inversión de orden entre líneas. Reserva cronológica V40–53."""

from functools import lru_cache
from math import exp
from statistics import median

import numpy as np

from .orden_monza import observaciones
from .ritmo_seco import Modelo, leer_vueltas


def factores(sector, gap_s, ventaja_s):
    return (
        1,
        int(sector == 2),
        int(sector == 3),
        min(2, gap_s),
        max(-2, min(2, ventaja_s)),
    )


def probabilidad(coef, sector, gap_s, ventaja_s):
    x = factores(sector, gap_s, ventaja_s)
    return 1 / (1 + exp(-sum(a * b for a, b in zip(coef, x))))


@lru_cache(maxsize=1)
def calibrar():
    vueltas = leer_vueltas()
    equipos = {v.piloto: v.equipo for v in vueltas}
    ritmo = Modelo([v for v in vueltas if v.numero < 40], equipos)
    ritmo_previo = {
        (v.piloto, v.numero): ritmo.predecir(v.piloto, v.compuesto, v.edad, v.numero)
        for v in vueltas
        if v.compuesto in ("HARD", "MEDIUM", "SOFT")
    }
    datos = []
    for r in observaciones():
        if r["vuelta_de_pits"] or r["gap_inicio_ms"] > 1000:
            continue
        n, s = r["vuelta"], r["sector"]
        gap = r["gap_inicio_ms"] / 1000
        ventaja = (
            ritmo_previo[r["delante"], n][s - 1] - ritmo_previo[r["detras"], n][s - 1]
        )
        datos.append((n, s, gap, float(ventaja), r["inversion"], r["gap_fin_ms"]))
    # Ajuste condicional al alcance previsto. La tasa es una inversión neta entre líneas.
    train = [r for r in datos if r[0] < 40 and r[3] > r[2]]
    x = np.array([factores(s, g, v) for _, s, g, v, _, _ in train])
    y = np.array([r[4] for r in train])
    beta = np.zeros(5)
    penal = np.diag([0.5, 2, 2, 2, 2])
    for _ in range(12):
        prob = 1 / (1 + np.exp(-(x @ beta)))
        beta += np.linalg.solve(
            x.T @ ((prob * (1 - prob))[:, None] * x) + penal,
            x.T @ (y - prob) - penal @ beta,
        )
    margen = round(median([r[5] for r in train if not r[4]]))
    reserva = [r for r in datos if r[0] >= 40 and r[3] > r[2]]
    p = [probabilidad(beta, s, g, v) for _, s, g, v, _, _ in reserva]
    return (
        tuple(beta.tolist()),
        margen,
        dict(
            alcances_ajuste=len(train),
            alcances_reserva=len(reserva),
            inversiones_reserva=sum(r[4] for r in reserva),
            esperadas_reserva=round(sum(p), 3),
            brier=round(
                float(np.mean([(a - r[4]) ** 2 for a, r in zip(p, reserva)])), 4
            ),
            margen_ms=margen,
            margen_reserva_ms=round(median(r[5] for r in reserva if not r[4])),
            desde_vuelta_reserva=40,
        ),
    )
