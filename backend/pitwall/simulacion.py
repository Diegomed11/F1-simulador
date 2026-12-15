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


@dataclass(frozen=True)
class EstadoCarrera:
    """Información observable antes de decidir en la vuelta indicada."""
    vuelta: int
    pista: Pista
    compuesto: Compuesto
    edad: int
    acumulado_s: float
    paradas_previas: int

    @classmethod
    def salida(cls, config: Configuracion):
        return cls(1, config.pista_inicial, config.compuesto_inicial, 0, 0.0, 0)


@dataclass(frozen=True)
class MuestraVuelta:
    leves: int
    graves: int
    variaciones: tuple[float, ...]
    pista_siguiente: Pista


@dataclass(frozen=True)
class Escenario:
    vueltas: tuple[MuestraVuelta, ...]
    servicios_s: tuple[float, ...]  # Por orden de parada, independiente de la vuelta.


def generar_escenario(config: Configuracion, pista: Pista, longitud: int,
                      semilla: int | np.random.SeedSequence, *,
                      pista_fija: bool = False) -> Escenario:
    if isinstance(semilla, np.random.SeedSequence):
        raiz = semilla
    elif type(semilla) is int and semilla >= 0:
        raiz = np.random.SeedSequence(semilla)
    else:
        raise ValueError("La semilla debe ser un entero no negativo.")
    clima, incidentes, gravedad, ritmo, pits = (np.random.default_rng(h) for h in raiz.spawn(5))
    muestras = []
    for _ in range(longitud):
        cantidad = int(incidentes.poisson(config.tasa_incidentes))
        graves = int(gravedad.binomial(cantidad, PROB_GRAVE))
        ruido = tuple(float(x) for x in ritmo.uniform(-0.35, 0.35, len(SECTORES_BASE_S)))
        if not pista_fija:
            fila = config.matriz[PISTAS.index(pista)]
            pista = PISTAS[clima.choice(len(PISTAS), p=fila)]
        muestras.append(MuestraVuelta(cantidad - graves, graves, ruido, pista))
    servicios = tuple(round(float(s), 3) for s in pits.triangular(2.0, 2.6, 4.5, longitud))
    return Escenario(tuple(muestras), servicios)


def avanzar_vuelta(estado: EstadoCarrera, muestra: MuestraVuelta,
                   nuevo: Compuesto | None, servicio_s: float) -> tuple[EstadoCarrera, Vuelta]:
    perdida = PENALIZACION_S[estado.compuesto][estado.pista] + DESGASTE_S[estado.compuesto] * estado.edad
    perdida += 1.2 * muestra.leves + (12.0 if muestra.graves else 0.0)
    sectores = tuple(
        round(base + perdida / len(SECTORES_BASE_S) + ruido, 3)
        for base, ruido in zip(SECTORES_BASE_S, muestra.variaciones, strict=True)
    )
    transito = 0.0
    if nuevo is not None:
        transito = TRANSITO_NEUTRALIZADO_S if muestra.graves else TRANSITO_PITS_S
    tiempo = round(sum(sectores) + transito + servicio_s, 3)
    acumulado = round(estado.acumulado_s + tiempo, 3)
    registro = Vuelta(
        numero=estado.vuelta, pista=estado.pista, compuesto=estado.compuesto, edad=estado.edad,
        leves=muestra.leves, graves=muestra.graves, sectores_s=sectores, monta_al_final=nuevo,
        transito_s=transito, servicio_s=servicio_s, tiempo_s=tiempo, acumulado_s=acumulado,
    )
    siguiente = EstadoCarrera(
        estado.vuelta + 1, muestra.pista_siguiente, nuevo or estado.compuesto,
        0 if nuevo else estado.edad + 1, acumulado, estado.paradas_previas + int(nuevo is not None),
    )
    return siguiente, registro


def simular_tramo(estado: EstadoCarrera, escenario: Escenario,
                  estrategia: Mapping[int, Compuesto]) -> tuple[EstadoCarrera, list[Vuelta]]:
    fin = estado.vuelta + len(escenario.vueltas)
    for numero, nuevo in estrategia.items():
        if type(numero) is not int or not estado.vuelta <= numero < fin:
            raise ValueError(f"Parada fuera del rango de vueltas: {numero}.")
        if not isinstance(nuevo, Compuesto):
            raise ValueError(f"Compuesto desconocido en la parada de la vuelta {numero}.")
    servicios = iter(escenario.servicios_s)
    historial = []
    for muestra in escenario.vueltas:
        nuevo = estrategia.get(estado.vuelta)
        estado, registro = avanzar_vuelta(estado, muestra, nuevo, next(servicios) if nuevo else 0.0)
        historial.append(registro)
    return estado, historial


def simular_carrera(
    config: Configuracion, estrategia: Mapping[int, Compuesto], semilla: int
) -> list[Vuelta]:
    """Corre una estrategia fija. Cada entrada indica qué montar al final de esa vuelta."""
    inicial = EstadoCarrera.salida(config)
    escenario = generar_escenario(config, inicial.pista, config.vueltas, semilla)
    return simular_tramo(inicial, escenario, estrategia)[1]
