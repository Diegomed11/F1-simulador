"""Órdenes de un muro en vivo, con el mismo sorteo y el historial ya observado."""

from functools import lru_cache
from itertools import groupby
import random
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field

from .api_monza import Entrada
from .competicion import Plan, base, correr, rivales
from .parrilla import cargar

router = APIRouter(prefix="/api")
Goma = Literal["HARD", "MEDIUM", "SOFT", "INTERMEDIATE", "SEGUIR"]
Instante = Annotated[int, Field(strict=True, ge=0, le=24 * 3600000)]
Vuelta = Annotated[int, Field(strict=True, ge=1, le=52)]


class Inicio(Entrada):
    piloto: str = "LEC"
    ambito: Literal["piloto", "equipo"] = "piloto"
    semilla: Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)] | None = None


class Orden(Entrada):
    piloto: str
    vuelta: Vuelta
    reloj_ms: Instante
    compuesto: Goma


class Cambio(Inicio):
    semilla: Annotated[int, Field(strict=True, ge=0, le=2**32 - 1)]
    anteriores: list[Orden] = Field(max_length=150)
    reloj_ms: Instante
    coche: str
    vuelta: Vuelta | None = None
    compuesto: Goma


@lru_cache(maxsize=1)
def causas_mecanicas():
    return tuple(
        r["causa_f1db"]
        for r in cargar("fiabilidad_2024/participaciones.csv")
        if r["categoria"] == "averia"
    )


def autorizados(p, ambito):
    try:
        return rivales(p, ambito)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.get("/coches-monza")
def coches():
    vueltas, inscritos, _, _, _, oficial, _ = base()
    parrilla = []
    for p, coche in inscritos.items():
        filas = vueltas[p]
        tandas = []
        for _, grupo in groupby(filas, key=lambda f: f["tanda"]):
            tanda = list(grupo)
            tandas.append(dict(compuesto=tanda[0]["compuesto"], vueltas=len(tanda)))
        historico = dict(
            puesto=oficial[p],
            tandas=tandas,
            paradas=[int(f["vuelta"]) for f in filas if f["entrada_pits"] == "1"],
        )
        parrilla.append(dict(coche, historico=historico))
    return sorted(parrilla, key=lambda x: x["cajon"])


@lru_cache(maxsize=5)
def simular(p, ambito, semilla, ordenes):
    # Dos escenarios equiprobables del experimento. El selector no consume el azar de incidentes ni de fiabilidad.
    clima = (
        "seco"
        if random.Random(f"{semilla}-meteorologia").random() < 0.5
        else "cambiante"
    )
    return correr(
        p,
        ambito,
        Plan(((15, "HARD"),), False),
        semilla,
        clima,
        0.08,
        ordenes_directo=ordenes,
    )


def publicar(c, semilla, ordenes):
    aperturas = {1: 0}
    for cruce in c["cruces"]:
        if cruce["sector"] == 3:
            aperturas.setdefault(cruce["vuelta"] + 1, cruce["reloj_ms"])
    avisos = []

    def anotar(t, tipo, titulo, detalle, piloto=None):
        avisos.append(
            dict(reloj_ms=t, tipo=tipo, titulo=titulo, detalle=detalle, piloto=piloto)
        )

    anterior = "seca"
    neutral = False
    for a in c["ambiente"]:
        n = a["vuelta"]
        if n not in aperturas:
            break
        t = aperturas[n]
        actual = a["superficie"]
        if anterior != actual:
            titulo = {
                "seca": "La pista se ha secado",
                "humeda": "Empieza a llover"
                if anterior == "seca"
                else "La pista empieza a secarse",
                "mojada": "Pista mojada",
            }[actual]
            anotar(
                t,
                "clima",
                titulo,
                "Valora montar intermedios."
                if actual != "seca"
                else "Vuelve a valorar los compuestos de seco.",
            )
        anterior = actual
        if a["graves"]:
            anotar(
                t,
                "neutralizacion",
                "Carrera neutralizada",
                "Baja el ritmo y cambia el coste de parar.",
            )
        elif neutral:
            anotar(t, "verde", "Bandera verde", "Se reanudan los adelantamientos.")
        neutral = bool(a["graves"])
        if a["leves"]:
            anotar(
                t,
                "incidente",
                "Incidente en pista",
                f"Incidentes leves en esta vuelta: {a['leves']}. Hay pérdida de ritmo.",
            )
    for e in c["incidentes_graves"]:
        anotar(
            e["reloj_ms"],
            "choque",
            "Choque de " + e["piloto"],
            "Dirección de Carrera investiga el incidente.",
            e["piloto"],
        )
    trad = {
        "Engine": "motor",
        "Power unit": "unidad de potencia",
        "Gearbox": "caja de cambios",
        "Brakes": "frenos",
        "Water leak": "circuito de refrigeración",
        "Hydraulics": "sistema hidráulico",
    }
    for p, r in c["resultado"].items():
        if not r["causa_retiro"]:
            continue
        if r["causa_retiro"] == "averia_mecanica":
            rng = random.Random(f"{semilla}-{p}-{r['vuelta_retiro']}")
            causa = trad[rng.choice(causas_mecanicas())]
            anotar(
                r["pista_ms"],
                "averia",
                f"{p} abandona por fallo de {causa}",
                "Su registro de sectores termina aquí.",
                p,
            )
        else:
            anotar(
                r["pista_ms"],
                "retiro",
                f"{p} abandona tras el accidente",
                "El coche queda fuera de carrera.",
                p,
            )
    if 54 in aperturas:
        anotar(
            aperturas[54],
            "meta",
            "Bandera a cuadros",
            "Los coches terminan al volver a cruzar la meta.",
        )
    for o in ordenes:
        anotar(
            o.reloj_ms,
            "orden",
            f"Orden confirmada para {o.piloto}",
            f"V{o.vuelta} · "
            + (
                {
                    "SEGUIR": "Seguir en pista",
                    "SOFT": "Montar blandos",
                    "MEDIUM": "Montar medios",
                    "HARD": "Montar duros",
                    "INTERMEDIATE": "Montar intermedios",
                }[o.compuesto]
            ),
            o.piloto,
        )
    ultimas = {(o.piloto, o.vuelta): o for o in ordenes}
    for (p, v), o in ultimas.items():
        if v != 52:
            continue
        pasos = [x for x in c["cruces"] if x["piloto"] == p]
        entrada = next(
            (x for x in pasos if x["vuelta"] == 52 and x["contexto"] == "entrada_pits"),
            None,
        )
        salida = next(
            (x for x in pasos if x["vuelta"] == 53 and x["contexto"] == "salida_pits"),
            None,
        )
        if entrada and salida and o.compuesto != salida["compuesto"]:
            anotar(
                entrada["reloj_ms"] - entrada["parcial_ms"],
                "orden",
                f"{p} entra por reglamento",
                "Debe usar un segundo compuesto de seco.",
                p,
            )
    return dict(
        semilla=semilla,
        inscritos=c["inscritos"],
        cruces=c["cruces"],
        ambiente=c["ambiente"],
        resultado=c["resultado"],
        avisos=sorted(avisos, key=lambda e: e["reloj_ms"]),
        ordenes=ordenes,
        seleccion=c["seleccion"],
    )


@router.post("/iniciar-monza")
def iniciar(q: Inicio):
    autorizados(q.piloto, q.ambito)
    semilla = q.semilla if q.semilla is not None else secrets.randbits(32)
    return publicar(simular(q.piloto, q.ambito, semilla, ()), semilla, [])


@router.post("/orden-monza")
def ordenar(q: Cambio):
    jugadores = autorizados(q.piloto, q.ambito)
    if q.coche not in jugadores or any(o.piloto not in jugadores for o in q.anteriores):
        raise HTTPException(422, "La orden debe ser para uno de tus coches.")
    tiempos = [o.reloj_ms for o in q.anteriores] + [q.reloj_ms]
    if tiempos != sorted(tiempos):
        raise HTTPException(422, "Las órdenes deben respetar el reloj de carrera.")
    historial = tuple(
        (
            o.piloto,
            o.vuelta,
            o.reloj_ms,
            None if o.compuesto == "SEGUIR" else o.compuesto,
        )
        for o in q.anteriores
    )
    c = simular(q.piloto, q.ambito, q.semilla, historial)
    r = c["resultado"][q.coche]
    if q.reloj_ms >= r["pista_ms"]:
        raise HTTPException(422, "Este coche ya terminó su carrera.")
    # El último momento para desviar el coche es el comienzo de S3.
    # La ventana se define por la distancia ya recorrida, incluso si un retiro futuro es aún desconocido.
    previos = [
        x for x in c["cruces"] if x["piloto"] == q.coche and x["reloj_ms"] <= q.reloj_ms
    ]
    ultima = previos[-1] if previos else None
    proxima = 1 if not ultima else ultima["vuelta"] + int(ultima["sector"] >= 2)
    objetivo = q.vuelta or proxima
    if objetivo < proxima or objetivo > 52:
        raise HTTPException(422, "Ya cerró la entrada a boxes para esa vuelta.")
    nueva = Orden(
        piloto=q.coche, vuelta=objetivo, reloj_ms=q.reloj_ms, compuesto=q.compuesto
    )
    h = historial + (
        (
            q.coche,
            objetivo,
            q.reloj_ms,
            None if q.compuesto == "SEGUIR" else q.compuesto,
        ),
    )
    return publicar(
        simular(q.piloto, q.ambito, q.semilla, h), q.semilla, [*q.anteriores, nueva]
    )
