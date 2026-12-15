"""API pública de la carrera de Monza."""

from functools import lru_cache
import secrets

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from .competicion import base, correr
from .parrilla import cargar

app = FastAPI(title="F1 simulador", version="1.0.0")


class Inicio(BaseModel):
    model_config = ConfigDict(extra="forbid")
    semilla: int | None = Field(default=None, strict=True, ge=0, lt=2**32)


@app.get("/api/coches-monza")
def coches():
    inscritos = base().inscritos
    return sorted(inscritos.values(), key=lambda d: d["cajon"])


@lru_cache(maxsize=1)
def causas_mecanicas():
    traduccion = {
        "Engine": "motor",
        "Power unit": "unidad de potencia",
        "Gearbox": "caja de cambios",
        "Brakes": "frenos",
        "Water leak": "circuito de refrigeración",
        "Hydraulics": "sistema hidráulico",
    }
    return tuple(
        traduccion[r["causa_f1db"]]
        for r in cargar("fiabilidad_2024/participaciones.csv")
        if r["categoria"] == "averia"
    )


def avisos(carrera):
    for fila in carrera["ambiente"]:
        n = fila["leves"]
        if n:
            yield dict(
                reloj_ms=fila["reloj_ms"],
                tipo="incidente",
                titulo="Incidente leve" if n == 1 else f"{n} incidentes leves",
            )
    for impacto in carrera["impactos"]:
        yield dict(**impacto, tipo="choque", titulo="Choque de " + impacto["piloto"])
    for p, r in carrera["resultado"].items():
        if r["causa_retiro"] == "averia_mecanica":
            causas = causas_mecanicas()
            causa = causas[int(carrera["causas"][p] * len(causas))]
            yield dict(
                reloj_ms=r["pista_ms"],
                tipo="averia",
                piloto=p,
                titulo=f"{p} abandona por fallo de {causa}",
            )


@lru_cache(maxsize=5)
def simular(semilla: int):
    carrera = correr(semilla)
    carrera["avisos"] = sorted(avisos(carrera), key=lambda e: e["reloj_ms"])
    del carrera["causas"]
    return carrera


@app.post("/api/iniciar-monza")
def iniciar(q: Inicio):
    return simular(q.semilla if q.semilla is not None else secrets.randbits(32))


def mostrar():
    """Muestra una parte de la respuesta HTTP sin iniciar un servidor."""
    import json

    from .consola import ejemplo

    carrera, _ = ejemplo()
    print("8. FastAPI | De los tiempos a la pantalla")
    print(f"POST /api/iniciar-monza  |  semilla = {carrera['semilla']}")
    print("Primer cruce de sector de la respuesta, en milisegundos")
    print(json.dumps(carrera["cruces"][0], indent=2, ensure_ascii=False))
    print("Primeros avisos | Reloj de carrera y tiempo de reproducción a 64x")
    for evento in sorted(avisos(carrera), key=lambda e: e["reloj_ms"])[:2]:
        segundos = evento["reloj_ms"] / 1000
        print(f"{segundos:8.3f} s    {segundos/64:5.2f} s    {evento['titulo']}")
    print(
        "La web sitúa cada coche entre cruces y muestra cada aviso al llegar su hora."
    )


if __name__ == "__main__":
    mostrar()
