"""Reloj en seco de 20 coches con el calendario de paradas de Monza 2024."""

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass, asdict
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from statistics import median

import numpy as np

from .fiabilidad import estimar_por_coche
from .orden_monza import milisegundos
from .ritmo_seco import DATOS, ajustar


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
FIABILIDAD_PREDETERMINADA = "coches"
MODOS_FIABILIDAD = (
    FIABILIDAD_PREDETERMINADA,
    "parrilla",
    "equipos",
    "sin_fallas",
    *sorted(EQUIPOS.values()),
)


def tasas_fiabilidad():
    return {
        r["equipo"]: float(r["p_por_vuelta"])
        for r in cargar("fiabilidad_2024/por_equipo.csv")
    }


def perfiles_mecanicos(coches):
    equipos = {p: EQUIPOS[filas[0]["equipo"]] for p, filas in coches.items()}
    return estimar_por_coche(equipos, cargar("fiabilidad_2024/participaciones.csv"))


def riesgos_por_piloto(coches, modo, tasas, perfiles=None):
    if modo == "coches":
        if perfiles is None:
            perfiles = perfiles_mecanicos(coches)
        return {p: perfiles[p]["p_averia_estimada"] for p in coches}
    if modo == "sin_fallas":
        return dict.fromkeys(coches, 0.0)
    if modo == "equipos":
        return {p: tasas[EQUIPOS[f[0]["equipo"]]] for p, f in coches.items()}
    clave = "TOTAL" if modo == "parrilla" else modo
    if clave not in tasas or modo == "TOTAL":
        raise ValueError("Modo de fiabilidad desconocido.")
    return dict.fromkeys(coches, tasas[clave])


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
    sancion_en_parada_ms: int = 0
    estado: str = "en_carrera"
    puesto_cruce: int = 0
    gap_cruce_ms: int = 0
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


def trayectoria(filas, modelo, perdidas, simular, riesgo, rng):
    pasos = []
    reloj = 0
    piloto = filas[0]["piloto"]
    # Prolongar la última tanda de un doblado permite que su distancia de
    # simulación dependa de la bandera y no de sus vueltas oficiales.
    limite = 53 if simular and piloto != "TSU" else len(filas)
    carril_previo = 0
    for n in range(1, limite + 1):
        # Transición al iniciar la vuelta. El estado retirado es absorbente:
        # se devuelve el historial existente antes de emitir S1, pits u otra vuelta.
        if simular and rng.random() < riesgo:
            return pasos, "averia_mecanica"
        fila = filas[min(n, len(filas)) - 1]
        extension = max(0, n - len(filas))
        edad = int(fila["edad_inicio"]) + extension
        goma = fila["compuesto"]
        entrada = not extension and fila["entrada_pits"] == "1"
        salida = bool(carril_previo)
        if not simular or n == 1:
            parciales = parciales_reloj(fila)
        else:
            parciales = [
                round(1000 * v) for v in modelo.predecir(piloto, goma, edad, n)
            ]
            if entrada:
                parciales[2] += perdidas[0]
            if salida:
                parciales[0] += carril_previo + perdidas[1]
        for sector, duracion in enumerate(parciales, 1):
            contexto = "pista"
            if n == 1 and sector == 1:
                contexto = "salida"
            if sector == 3 and entrada:
                contexto = "entrada_pits"
            if sector == 1 and salida:
                contexto = "salida_pits"
            if duracion <= 0:
                raise ValueError("Duración de sector inválida")
            reloj += duracion
            paso = Paso(piloto, n, sector, duracion, reloj, goma, edad, contexto)
            if contexto == "entrada_pits":
                paso.carril_ms = milisegundos(fila["carril_oficial_s"])
                paso.sancion_en_parada_ms = milisegundos(fila["sancion_en_parada_s"])
            pasos.append(paso)
        carril_previo = milisegundos(fila["carril_oficial_s"]) if entrada else 0
    return pasos, "abandono_historico" if piloto == "TSU" else None


def cerrar_carrera(trayectorias, retiros):
    bandera = min(
        (p[-1].reloj_ms for p in trayectorias.values() if p and p[-1].vuelta == 53),
        default=float("inf"),
    )
    for piloto, pasos in trayectorias.items():
        for j, paso in enumerate(pasos):
            if paso.sector == 3 and paso.reloj_ms >= bandera:
                trayectorias[piloto] = pasos[: j + 1]
                retiros.pop(piloto, None)  # La bandera precede al siguiente sorteo.
                break


def inversiones(antes, ahora, vuelta, sector):
    """Compara todas las parejas que completaron ambas líneas, incluidos saltos múltiples."""
    comunes = [p for p in antes if p in ahora]
    cambios = []
    for pierde, gana in combinations(sorted(comunes, key=antes.get), 2):
        a, b = ahora[pierde], ahora[gana]
        if antes[pierde] == antes[gana] or b.reloj_ms >= a.reloj_ms:
            continue
        causa = "pista"
        if sector == 0:
            causa = "ajuste_final"
        elif "salida" in (a.contexto, b.contexto):
            causa = "salida"
        elif any(p.contexto in ("entrada_pits", "salida_pits") for p in (a, b)):
            causa = "pits"
        cambios.append(
            dict(vuelta=vuelta, sector=sector, gana=gana, pierde=pierde, contexto=causa)
        )
    return cambios


def carrera(coches, ajustes, modelo, perdidas, simular, riesgos=None, semilla=42):
    caminos, retiros = {}, {}
    if simular and riesgos is None:
        riesgos = riesgos_por_piloto(coches, FIABILIDAD_PREDETERMINADA, {})
    for piloto, filas in coches.items():
        # Cada dorsal conserva su secuencia al comparar tasas con la misma semilla.
        rng = (
            np.random.default_rng([semilla, int(filas[0]["dorsal"])])
            if simular
            else None
        )
        riesgo = riesgos[piloto] if riesgos is not None else 0
        caminos[piloto], causa = trayectoria(
            filas, modelo, perdidas, simular, riesgo, rng
        )
        if causa:
            retiros[piloto] = causa
    cerrar_carrera(caminos, retiros)
    return clasificar(coches, caminos, retiros, ajustes)


def clasificar(coches, caminos, retiros, ajustes, detalle=True):
    for piloto, camino in caminos.items():
        if camino:
            camino[-1].estado = "retirado" if piloto in retiros else "meta"
    lineas = defaultdict(dict)
    if detalle:
        for piloto, camino in caminos.items():
            for paso in camino:
                lineas[paso.vuelta, paso.sector][piloto] = paso
    antes = {p: int(f[0]["cajon"]) for p, f in coches.items()}
    cambios = []
    for (n, s), ahora in sorted(lineas.items()):
        cambios.extend(inversiones(antes, ahora, n, s))
        orden = sorted(ahora.values(), key=lambda p: p.reloj_ms)
        for puesto, paso in enumerate(orden, 1):
            paso.puesto_cruce = puesto
            paso.gap_cruce_ms = paso.reloj_ms - orden[0].reloj_ms
        antes = {p: x.reloj_ms for p, x in ahora.items()}

    # Las sanciones sólo reordenan a clasificados a la misma distancia.
    fin = {p: camino[-1] for p, camino in caminos.items() if camino}
    # Una avería en la salida tiene reloj cero; este origen nunca se emite como cruce.
    for p in coches:
        if p not in fin:
            fin[p] = Paso(p, 0, 0, 0, 0, coches[p][0]["compuesto"], 0, "salida")
    ajustes = {p: 0 if p in retiros else valor for p, valor in ajustes.items()}
    for vueltas in sorted({x.vuelta for x in fin.values()}):
        grupo = {
            p: x for p, x in fin.items() if x.vuelta == vueltas and p not in retiros
        }
        corregido = {
            p: Paso(
                p, vueltas, 0, 0, x.reloj_ms + ajustes[p], x.compuesto, x.edad, "meta"
            )
            for p, x in grupo.items()
        }
        cambios.extend(
            inversiones(
                {p: x.reloj_ms for p, x in grupo.items()}, corregido, vueltas, 0
            )
        )
    orden = sorted(
        fin, key=lambda p: (p in retiros, -fin[p].vuelta, fin[p].reloj_ms + ajustes[p])
    )
    ganador = next((p for p in orden if p not in retiros), None)
    resultado = {}
    for pos, p in enumerate(orden, 1):
        x = fin[p]
        total = x.reloj_ms + ajustes[p]
        deficit = fin[ganador].vuelta - x.vuelta if ganador is not None else None
        brecha = None
        if deficit == 0 and p not in retiros:
            brecha = total - (fin[ganador].reloj_ms + ajustes[ganador])
        resultado[p] = dict(
            puesto=None if p in retiros else pos,
            causa_retiro=retiros.get(p),
            vuelta_retiro=x.vuelta + 1 if p in retiros else None,
            vueltas=x.vuelta,
            pista_ms=x.reloj_ms,
            ajuste_ms=ajustes[p],
            total_ms=total,
            vueltas_perdidas=deficit,
            brecha_ms=brecha,
        )
    if not detalle:
        return dict(resultado=resultado)
    cronologia = sorted(
        (x for camino in caminos.values() for x in camino),
        key=lambda p: (p.reloj_ms, p.piloto),
    )
    return dict(
        cruces=[asdict(x) for x in cronologia], cambios=cambios, resultado=resultado
    )


@lru_cache(maxsize=1)
def referencia():
    filas = cargar("monza_2024_vueltas.csv")
    coches = defaultdict(list)
    for f in filas:
        if f["completada"] == "1":
            coches[f["piloto"]].append(f)
    oficial = cargar("monza_2024_conciliacion.csv")
    ajustes = {
        p: sum(milisegundos(v["ajuste_resultado_s"]) for v in vueltas)
        for p, vueltas in coches.items()
    }
    modelo = ajustar()
    perdidas = perdida_base(coches, modelo)
    observado = carrera(coches, ajustes, modelo, perdidas, False)
    return coches, ajustes, modelo, perdidas, oficial, observado


@lru_cache(maxsize=2)
def carrera_con_tasa_comun(semilla):
    coches, ajustes, modelo, perdidas, _, _ = referencia()
    riesgos = riesgos_por_piloto(coches, "parrilla", tasas_fiabilidad())
    return carrera(coches, ajustes, modelo, perdidas, True, riesgos, semilla)


@lru_cache(maxsize=3)
def comparar(fiabilidad=FIABILIDAD_PREDETERMINADA, semilla=42):
    if not 0 <= semilla <= 2**32 - 1:
        raise ValueError("Semilla fuera de rango.")
    coches, ajustes, modelo, perdidas, oficial, observado = referencia()
    tasas = tasas_fiabilidad()
    perfiles = perfiles_mecanicos(coches)
    riesgos = riesgos_por_piloto(coches, fiabilidad, tasas, perfiles)
    comun = carrera_con_tasa_comun(semilla)
    simulado = (
        comun
        if fiabilidad == "parrilla"
        else carrera(coches, ajustes, modelo, perdidas, True, riesgos, semilla)
    )
    resumen = []
    for r in oficial:
        p = r["piloto"]
        a, b = observado["resultado"][p], simulado["resultado"][p]
        if (
            a["puesto"]
            != (None if r["puesto_oficial"] == "NC" else int(r["puesto_oficial"]))
            or a["vueltas"] != int(r["vueltas"])
            or a["total_ms"] != milisegundos(r["tiempo_fia_s"])
        ):
            raise ValueError(f"El reloj histórico de {p} no reproduce 4A.")
        resumen.append(
            dict(
                piloto=p,
                dorsal=int(coches[p][0]["dorsal"]),
                cajon=int(coches[p][0]["cajon"]),
                equipo=coches[p][0]["equipo"],
                **perfiles[p],
                p_por_vuelta=riesgos[p],
                fiabilidad_por_vuelta=1 - riesgos[p],
                causa_retiro_sim=b["causa_retiro"],
                vuelta_retiro_sim=b["vuelta_retiro"],
                puesto_tasa_comun=comun["resultado"][p]["puesto"],
                causa_retiro_comun=comun["resultado"][p]["causa_retiro"],
                vuelta_retiro_comun=comun["resultado"][p]["vuelta_retiro"],
                puesto_4a=a["puesto"],
                puesto_sim=b["puesto"],
                vueltas_4a=a["vueltas"],
                vueltas_sim=b["vueltas"],
                brecha_4a_ms=a["brecha_ms"],
                brecha_sim_ms=b["brecha_ms"],
                tiempo_4a_ms=a["total_ms"],
                tiempo_sim_ms=b["total_ms"],
                error_brecha_ms=b["brecha_ms"] - a["brecha_ms"]
                if a["brecha_ms"] is not None and b["brecha_ms"] is not None
                else None,
            )
        )
    return dict(
        fiabilidad=fiabilidad,
        semilla=semilla,
        tasas=tasas,
        observado=observado,
        simulado=simulado,
        comparacion=resumen,
        entrada_neta_ms=perdidas[0],
        salida_menos_carril_ms=perdidas[1],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--destino",
        type=Path,
        help="Exportar clasificación, cruces y cambios por sector",
    )
    parser.add_argument(
        "--fiabilidad",
        default=FIABILIDAD_PREDETERMINADA,
        choices=MODOS_FIABILIDAD,
    )
    parser.add_argument("--semilla", type=int, default=42)
    args = parser.parse_args()
    datos = comparar(args.fiabilidad, args.semilla)
    for r in datos["comparacion"]:
        gap = r["brecha_sim_ms"]
        detalle = f" · +{gap / 1000:.3f} s" if gap is not None else ""
        if r["causa_retiro_sim"]:
            detalle += f" · {r['causa_retiro_sim']} en V{r['vuelta_retiro_sim']}"
        print(
            f"{r['piloto']}  4A {r['puesto_4a'] or 'NC'} → 4C {r['puesto_sim'] or 'NC'}"
            f"   {r['vueltas_sim']} vueltas{detalle}"
        )
    if args.destino:
        args.destino.mkdir(parents=True, exist_ok=True)
        archivos = {"clasificacion": datos["comparacion"]}
        for modo in ("observado", "simulado"):
            for tabla in ("cruces", "cambios"):
                archivos[f"{tabla}_{modo}"] = datos[modo][tabla]
        for nombre, filas in archivos.items():
            with (args.destino / f"{nombre}.csv").open(
                "w", encoding="utf-8", newline=""
            ) as f:
                campos = (
                    filas[0].keys()
                    if filas
                    else (
                        Paso.__dataclass_fields__
                        if nombre.startswith("cruces")
                        else ("vuelta", "sector", "gana", "pierde", "contexto")
                    )
                )
                w = csv.DictWriter(f, campos, lineterminator="\n")
                w.writeheader()
                w.writerows(filas)


if __name__ == "__main__":
    main()
