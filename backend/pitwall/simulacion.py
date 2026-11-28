"""Simulación por vueltas. Tiempos en segundos, redondeados al milisegundo."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
import math

import numpy as np


class Pista(StrEnum):
    SECA = "seca"
    HUMEDA = "humeda"
    MOJADA = "mojada"


class Compuesto(StrEnum):
    SECO = "seco"
    INTERMEDIO = "intermedio"


PISTAS = tuple(Pista)
MATRIZ_BASE = (
    (0.85, 0.14, 0.01),
    (0.20, 0.60, 0.20),
    (0.03, 0.22, 0.75),
)
SECTORES_BASE_S = (27.0, 32.0, 29.0)
# Segundos extra por vuelta según la superficie y el juego montado.
PENALIZACION_S = {
    Compuesto.SECO: {Pista.SECA: 0.0, Pista.HUMEDA: 3.0, Pista.MOJADA: 9.0},
    Compuesto.INTERMEDIO: {Pista.SECA: 2.4, Pista.HUMEDA: 0.0, Pista.MOJADA: 2.0},
}
DESGASTE_S = {Compuesto.SECO: 0.12, Compuesto.INTERMEDIO: 0.18}
PROB_GRAVE = 0.25
TRANSITO_PITS_S = 18.0
TRANSITO_NEUTRALIZADO_S = 10.0


@dataclass(frozen=True)
class Configuracion:
    vueltas: int = 30
    tasa_incidentes: float = 0.15
    pista_inicial: Pista = Pista.SECA
    compuesto_inicial: Compuesto = Compuesto.SECO
    matriz: tuple[tuple[float, ...], ...] = MATRIZ_BASE

    def __post_init__(self):
        if type(self.vueltas) is not int or self.vueltas < 1:
            raise ValueError("El número de vueltas debe ser un entero positivo.")
        if not math.isfinite(self.tasa_incidentes) or self.tasa_incidentes < 0:
            raise ValueError("La tasa de incidentes debe ser finita y no negativa.")
        if not isinstance(self.pista_inicial, Pista):
            raise ValueError("La pista inicial debe ser un valor de Pista.")
        if not isinstance(self.compuesto_inicial, Compuesto):
            raise ValueError("El compuesto inicial debe ser un valor de Compuesto.")
        matriz = np.asarray(self.matriz, dtype=float)
        if matriz.shape != (3, 3) or not np.isfinite(matriz).all() or (matriz < 0).any():
            raise ValueError("La matriz debe tener 3 × 3 probabilidades finitas y no negativas.")
        if not np.allclose(matriz.sum(axis=1), 1.0, atol=1e-12, rtol=0):
            raise ValueError("Cada fila de la matriz de transición debe sumar 1.")


@dataclass(frozen=True)
class Vuelta:
    numero: int
    pista: Pista
    compuesto: Compuesto
    edad: int  # Vueltas completadas por este juego antes de comenzar la vuelta.
    leves: int
    graves: int
    sectores_s: tuple[float, ...]
    monta_al_final: Compuesto | None
    transito_s: float
    servicio_s: float
    tiempo_s: float
    acumulado_s: float

    @property
    def neutralizada(self) -> bool:
        return self.graves > 0


def simular_carrera(
    config: Configuracion, estrategia: Mapping[int, Compuesto], semilla: int
) -> list[Vuelta]:
    """Corre una estrategia fija. Cada entrada indica qué montar al final de esa vuelta."""
    if type(semilla) is not int or semilla < 0:
        raise ValueError("La semilla debe ser un entero no negativo.")
    for numero, nuevo in estrategia.items():
        if type(numero) is not int or not 1 <= numero <= config.vueltas:
            raise ValueError(f"Parada fuera del rango de vueltas: {numero}.")
        if not isinstance(nuevo, Compuesto):
            raise ValueError(f"Compuesto desconocido en la parada de la vuelta {numero}.")

    # El primer servicio usa la primera muestra de pits aunque se aplace varias vueltas.
    # Los sorteos de una estrategia no desplazan el clima, los incidentes ni el ritmo.
    clima, incidentes, gravedad, ritmo, pits = (
        np.random.default_rng(hija) for hija in np.random.SeedSequence(semilla).spawn(5)
    )
    pista, compuesto = config.pista_inicial, config.compuesto_inicial
    edad = 0
    acumulado = 0.0
    historial = []
    for numero in range(1, config.vueltas + 1):
        nuevo = estrategia.get(numero)
        cantidad = int(incidentes.poisson(config.tasa_incidentes))
        graves = int(gravedad.binomial(cantidad, PROB_GRAVE))
        leves = cantidad - graves
        perdida = PENALIZACION_S[compuesto][pista] + DESGASTE_S[compuesto] * edad
        perdida += 1.2 * leves + (12.0 if graves else 0.0)
        variaciones = ritmo.uniform(-0.35, 0.35, len(SECTORES_BASE_S))
        sectores = tuple(
            round(base + perdida / len(SECTORES_BASE_S) + float(ruido), 3)
            for base, ruido in zip(SECTORES_BASE_S, variaciones)
        )
        transito = servicio = 0.0
        if nuevo is not None:
            transito = TRANSITO_NEUTRALIZADO_S if graves else TRANSITO_PITS_S
            servicio = round(float(pits.triangular(2.0, 2.6, 4.5)), 3)
        tiempo = round(sum(sectores) + transito + servicio, 3)
        acumulado = round(acumulado + tiempo, 3)
        historial.append(Vuelta(
            numero=numero, pista=pista, compuesto=compuesto, edad=edad,
            leves=leves, graves=graves, sectores_s=sectores, monta_al_final=nuevo,
            transito_s=transito, servicio_s=servicio, tiempo_s=tiempo, acumulado_s=acumulado,
        ))
        if nuevo is not None:
            compuesto, edad = nuevo, 0
        else:
            edad += 1
        if numero < config.vueltas:
            fila = config.matriz[PISTAS.index(pista)]
            pista = PISTAS[clima.choice(len(PISTAS), p=fila)]
    return historial
