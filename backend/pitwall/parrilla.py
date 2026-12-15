"""Reloj en seco de 20 coches con el calendario de paradas de Monza 2024."""

import csv
from collections import defaultdict
from dataclasses import dataclass, asdict
from statistics import median


from .fiabilidad import estimar_por_coche
from .orden_monza import milisegundos
from .ritmo_seco import DATOS


def cargar(nombre):
    with (DATOS / nombre).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


# La tabla histórica usa nombres de escudería con proveedor de motor.
EQUIPOS = {
    "Alpine Renault": "alpine",
    "Aston Martin Aramco Mercedes": "aston-martin",
    "Ferrari": "ferrari",
    "Haas Ferrari": "haas",
    "Kick Sauber Ferrari": "kick-sauber",
    "McLaren Mercedes": "mclaren",
    "Mercedes": "mercedes",
    "RB Honda RBPT": "rb",
    "Red Bull Racing Honda RBPT": "red-bull",
    "Williams Mercedes": "williams",
}


def perfiles_mecanicos(coches):
    equipos = {p: EQUIPOS[filas[0]["equipo"]] for p, filas in coches.items()}
    return estimar_por_coche(equipos, cargar("fiabilidad_2024/participaciones.csv"))


def parciales_reloj(fila):
    """Los dos últimos parciales anclan el primer intermedio al reloj oficial."""
    vuelta = milisegundos(fila["vuelta_reloj_s"])
    s2, s3 = (milisegundos(fila[k]) for k in ("s2", "s3"))
    return (vuelta - s2 - s3, s2, s3)


@dataclass
class Paso:
    piloto: str
    vuelta: int
    sector: int
    parcial_ms: int
    reloj_ms: int
    compuesto: str
    edad: int
    contexto: str
    carril_ms: int = 0
    estado: str = "en_carrera"
    servicio_ms: int | None = None
    cola_ms: int = 0


def perdida_base(coches, modelo):
    """Descompone la pérdida neta de pits en S3 de entrada y S1 de salida.

    Del exceso de S1 se resta el tiempo de carril para volver a aplicar
    exactamente el de cada parada, incluidas las esperas históricas.
    """
    entradas, salidas = [], []
    for piloto, filas in coches.items():
        for antes, despues in zip(filas, filas[1:]):
            if antes["entrada_pits"] != "1":
                continue
            if despues["salida_pits"] != "1":
                raise ValueError(f"Falta salida de pits de {piloto} V{antes['vuelta']}")
            if int(antes["sancion_en_parada_s"]):
                continue
            for fila, sector, muestra in ((antes, 2, entradas), (despues, 0, salidas)):
                base = modelo.predecir(
                    piloto,
                    fila["compuesto"],
                    int(fila["edad_inicio"]),
                    int(fila["vuelta"]),
                )
                exceso = parciales_reloj(fila)[sector] - round(1000 * base[sector])
                if sector == 0:
                    exceso -= milisegundos(antes["carril_oficial_s"])
                muestra.append(exceso)
    return round(median(entradas)), round(median(salidas))


def cargar_vueltas():
    coches = defaultdict(list)
    for fila in cargar("monza_2024_vueltas.csv"):
        if fila["completada"] == "1":
            coches[fila["piloto"]].append(fila)
    return coches


def clasificar(inscritos, caminos, retiros):
    """Primero distancia, luego tiempo. Un retiro en parrilla no produce cruces."""
    resultado = {}
    for p, pasos in caminos.items():
        if pasos:
            pasos[-1].estado = "retirado" if p in retiros else "meta"
        resultado[p] = dict(
            vueltas=pasos[-1].vuelta if pasos else 0,
            pista_ms=pasos[-1].reloj_ms if pasos else 0,
            causa_retiro=retiros.get(p),
        )

    orden = sorted(
        inscritos,
        key=lambda p: (
            -resultado[p]["vueltas"],
            resultado[p]["pista_ms"],
            inscritos[p]["cajon"],
        ),
    )
    lider = resultado[orden[0]]
    for puesto, p in enumerate(orden, 1):
        fila = resultado[p]
        fila["puesto"] = (
            puesto if lider["vueltas"] == 53 and fila["vueltas"] >= 47 else None
        )
        fila["vueltas_perdidas"] = lider["vueltas"] - fila["vueltas"]
        fila["brecha_ms"] = (
            fila["pista_ms"] - lider["pista_ms"]
            if not fila["vueltas_perdidas"] and p not in retiros
            else None
        )
    cruces = sorted(
        (x for pasos in caminos.values() for x in pasos),
        key=lambda x: (x.reloj_ms, x.piloto),
    )
    return dict(cruces=[asdict(x) for x in cruces], resultado=resultado)
