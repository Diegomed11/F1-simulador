"""Muro de boxes. Cada petición reproduce las decisiones confirmadas desde la salida."""

import json
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .monza import comparar_monza
from .api_monza import router as monza_router
from .directo import router as directo_router
from .parrilla import (
    FIABILIDAD_PREDETERMINADA,
    MODOS_FIABILIDAD,
    comparar as comparar_parrilla,
)
from .estado import PuntoGuardado, leer_punto
from .montecarlo import comparar, resumir
from .simulacion import (
    Compuesto, Configuracion, EstadoCarrera, Pista, Vuelta, generar_escenario, simular_tramo,
)

app = FastAPI(title="F1 simulador", version="0.3.0")
app.include_router(directo_router)
app.include_router(monza_router)
REFERENCIA = Path(__file__).resolve().parents[2] / "ejemplos" / "estado_v18.json"
CantidadVueltas = Annotated[int, Field(strict=True, ge=1, le=60)]
Semilla = Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Carrera(Entrada):
    vueltas: CantidadVueltas = 30
    semilla: Semilla = 42
    tasa_incidentes: float = Field(default=0.15, ge=0, le=5, allow_inf_nan=False)
    pista_inicial: Pista = Pista.SECA
    compuesto_inicial: Compuesto = Compuesto.SECO
    decisiones: list[Compuesto | None] = Field(default_factory=list, max_length=60)

    @model_validator(mode="after")
    def validar_distancia(self):
        if len(self.decisiones) > self.vueltas:
            raise ValueError("Hay más decisiones que vueltas de carrera.")
        return self


class Decision(Entrada):
    carrera: Carrera
    montar: Compuesto | None


class Experimento(Entrada):
    carrera: Carrera
    parada_a: CantidadVueltas
    parada_b: CantidadVueltas
    repeticiones: int = Field(default=5000, strict=True, ge=2, le=10000)
    semilla_mc: Semilla = 2026


class Telemetria(BaseModel):
    carrera: Carrera
    estado: EstadoCarrera | None  # La bandera a cuadros cierra el último punto de decisión.
    historial: list[Vuelta]


class Resultado(BaseModel):
    tiempo_medio_a_s: float
    tiempo_medio_b_s: float
    delta_medio_s: float
    ic95_media_s: tuple[float, float]
    conteos: dict[str, int]
    proporciones: dict[str, float]


def reconstruir(carrera: Carrera) -> tuple[PuntoGuardado, list[Vuelta]]:
    config = Configuracion(vueltas=carrera.vueltas, tasa_incidentes=carrera.tasa_incidentes,
                           pista_inicial=carrera.pista_inicial, compuesto_inicial=carrera.compuesto_inicial)
    paradas = {n: montar for n, montar in enumerate(carrera.decisiones, 1) if montar is not None}
    inicial = EstadoCarrera.salida(config)
    pasado = generar_escenario(config, inicial.pista, len(carrera.decisiones), carrera.semilla)
    observado, historial = simular_tramo(inicial, pasado, paradas)
    return PuntoGuardado(config, carrera.semilla, tuple(paradas.items()), observado), historial


@app.post("/api/carreras")
def telemetria(carrera: Carrera) -> Telemetria:
    punto, historial = reconstruir(carrera)
    estado = punto.estado if punto.estado.vuelta <= carrera.vueltas else None
    return Telemetria(carrera=carrera, estado=estado, historial=historial)


@app.get("/api/referencia")
def referencia() -> Telemetria:
    punto = leer_punto(json.loads(REFERENCIA.read_text(encoding="utf-8")))
    config = punto.config
    previas = dict(punto.paradas)
    return telemetria(Carrera(vueltas=config.vueltas, semilla=punto.semilla_carrera,
                              pista_inicial=config.pista_inicial, compuesto_inicial=config.compuesto_inicial,
                              tasa_incidentes=config.tasa_incidentes,
                              decisiones=[previas.get(n) for n in range(1, punto.estado.vuelta)]))


@app.post("/api/vueltas")
def avanzar(decision: Decision) -> Telemetria:
    carrera = decision.carrera
    if len(carrera.decisiones) == carrera.vueltas:
        raise HTTPException(409, "La carrera ya terminó.")
    actualizada = carrera.model_copy(update={"decisiones": [*carrera.decisiones, decision.montar]})
    return telemetria(actualizada)


@app.post("/api/comparaciones")
def experimento(entrada: Experimento) -> Resultado:
    punto, _ = reconstruir(entrada.carrera)
    if punto.estado.vuelta > punto.config.vueltas:
        raise HTTPException(409, "La carrera ya terminó.")
    try:
        pares = comparar(punto, entrada.parada_a, entrada.parada_b, entrada.repeticiones, entrada.semilla_mc)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return Resultado(**resumir(pares))

class PlanMonza(Entrada):
    una: int = Field(default=15, strict=True, ge=1, le=52)
    primera: int = Field(default=16, strict=True, ge=1, le=51)
    segunda: int = Field(default=38, strict=True, ge=2, le=52)


@app.post("/api/monza")
def monza(plan: PlanMonza):
    try:
        return comparar_monza(plan.una, plan.primera, plan.segunda)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/parrilla")
def parrilla_monza(
    fiabilidad: str = FIABILIDAD_PREDETERMINADA,
    semilla: Annotated[int, Query(ge=0, le=2**32 - 1)] = 42,
):
    if fiabilidad not in MODOS_FIABILIDAD:
        raise HTTPException(422, "Modo de fiabilidad desconocido.")
    return comparar_parrilla(fiabilidad, semilla)
