from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .competicion import Plan, comparar_politicas, correr, rivales
from .explicacion import explicar

router = APIRouter(prefix="/api")
Vuelta = Annotated[int, Field(strict=True, ge=1, le=53)]


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Orden(Entrada):
    vuelta: Annotated[int, Field(strict=True, ge=1, le=52)]
    compuesto: Literal["MEDIUM", "HARD", "SOFT", "INTERMEDIATE"]
    piloto: str | None = None


class Politica(Entrada):
    ordenes: list[Orden] = Field(
        default_factory=lambda: [Orden(vuelta=15, compuesto="HARD")], max_length=104
    )
    adaptar_lluvia: bool = True

    def plan(self):
        return Plan(
            tuple((o.vuelta, o.compuesto) for o in self.ordenes if o.piloto is None),
            self.adaptar_lluvia,
            tuple(
                (o.piloto, o.vuelta, o.compuesto)
                for o in self.ordenes
                if o.piloto is not None
            ),
        )


class GranPremio(Entrada):
    piloto: str = "LEC"
    ambito: Literal["piloto", "equipo"] = "piloto"
    clima: Literal["seco", "variable"] = "seco"
    semilla: Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)] = 42
    tasa_incidentes: float = Field(default=0.08, ge=0, le=2, allow_inf_nan=False)
    a: Politica = Field(default_factory=Politica)
    b: Politica = Field(
        default_factory=lambda: Politica(
            ordenes=[
                Orden(vuelta=16, compuesto="HARD"),
                Orden(vuelta=38, compuesto="HARD"),
            ]
        )
    )
    desde: Vuelta = 1

    @model_validator(mode="after")
    def validar(self):
        elegidos = rivales(self.piloto, self.ambito)
        for plan in (self.a, self.b):
            claves = [(o.piloto, o.vuelta) for o in plan.ordenes]
            if len(set(claves)) != len(claves):
                raise ValueError("Hay dos órdenes para el mismo coche y vuelta.")
            if any(p and p not in elegidos for p, _ in claves):
                raise ValueError("La orden pertenece a otro equipo.")
        return self


class Corrida(GranPremio):
    politica: Literal["A", "B"] = "A"


class Pregunta(Corrida):
    vuelta: Vuelta
    consultar_piloto: str


class Experimento(GranPremio):
    repeticiones: Annotated[int, Field(strict=True, ge=2, le=128)] = 24


@lru_cache(maxsize=3)
def corrida(p, ambito, a, b, desde, semilla, clima, tasa, letra):
    args = (semilla, clima, tasa)
    if letra == "A":
        return correr(p, ambito, a, *args)
    corte = 0
    if desde > 1:
        anterior = corrida(p, ambito, a, b, desde, *args, "A")
        q = next(
            (
                d
                for d in anterior["decisiones"]
                if d["piloto"] == p and d["vuelta"] == desde
            ),
            None,
        )
        if not q:
            raise HTTPException(422, "El piloto ya terminó antes de la vuelta elegida.")
        corte = q["reloj_ms"]
    return correr(p, ambito, b, *args, corte_ms=corte, plan_previo=a)


@router.post("/gran-premio")
def gran_premio(q: Corrida):
    return corrida(
        q.piloto,
        q.ambito,
        q.a.plan(),
        q.b.plan(),
        q.desde,
        q.semilla,
        q.clima,
        q.tasa_incidentes,
        q.politica,
    )


@router.post("/estrategias-monza")
def estrategias(q: Experimento):
    try:
        return comparar_politicas(
            q.piloto,
            q.ambito,
            q.a.plan(),
            q.b.plan(),
            q.semilla,
            q.clima,
            q.tasa_incidentes,
            q.repeticiones,
            q.desde,
        )
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/decision-monza")
def decision(q: Pregunta):
    carrera = gran_premio(q)
    fila = next(
        (
            d
            for d in carrera["decisiones"]
            if d["piloto"] == q.consultar_piloto and d["vuelta"] == q.vuelta
        ),
        None,
    )
    if not fila:
        raise HTTPException(422, "El coche no tomó una decisión en esa vuelta.")
    return explicar(fila)
