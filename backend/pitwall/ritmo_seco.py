"""Ritmo de pista libre en Monza 2024. Los tiempos y residuos son vectores S1/S2/S3."""

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from .generador import CongruencialLineal, SEMILLA_DEMO

DATOS = Path(__file__).with_name("datos")
COMPUESTOS = ("MEDIUM", "HARD", "SOFT")


@dataclass
class Vuelta:
    piloto: str
    equipo: str
    numero: int
    tanda: int
    compuesto: str
    edad: int
    sectores: tuple
    motivos: list
    gap: float | None = None


def leer_vueltas():
    control = json.loads((DATOS / "monza_2024_control.json").read_text())
    if control["muestras_con_lluvia"] or control["neutralizaciones"]:
        raise ValueError(
            "La selección de vueltas requiere revisar el clima y las neutralizaciones."
        )
    azules = defaultdict(list)
    for dorsal, fecha in control["azules"]:
        azules[dorsal].append(datetime.fromisoformat(fecha).timestamp())
    eliminadas = set(map(tuple, control["vueltas_eliminadas"]))
    with (DATOS / "monza_2024_vueltas.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    cruces = defaultdict(list)
    vueltas = []
    for r in filas:
        n, dorsal = int(r["vuelta"]), int(r["dorsal"])
        sectores = tuple(float(r[k]) if r[k] else None for k in ("s1", "s2", "s3"))
        motivos = []
        vuelta = Vuelta(
            r["piloto"],
            r["equipo"],
            n,
            int(r["tanda"] or 0),
            r["compuesto"],
            int(r["edad_inicio"] or 0),
            sectores,
            motivos,
        )
        vueltas.append(vuelta)
        if r["completada"] == "0":
            motivos.append("incompleta")
            continue
        if n == 1:
            motivos.append("salida")
        if r["entrada_pits"] == "1":
            motivos.append("entrada_pits")
        if r["salida_pits"] == "1":
            motivos.append("salida_pits")
        if None in sectores:
            motivos.append("parcial_ausente")
        if (dorsal, n) in eliminadas:
            motivos.append("vuelta_eliminada")
        inicio = datetime.fromisoformat(r["inicio_openf1_utc"]).timestamp()
        if any(
            inicio <= t < inicio + float(r["vuelta_openf1_s"]) for t in azules[dorsal]
        ):
            motivos.append("bandera_azul")
        fin = float(r["acumulado_pista_s"])
        # S3 de entrada y S1 de salida pueden discurrir por el carril paralelo.
        if r["entrada_pits"] == "0":
            cruces["meta"].append((fin, vuelta))
        if sectores[2] is not None:
            cruces["S2"].append((fin - sectores[2], vuelta))
            if sectores[1] is not None and r["salida_pits"] == "0":
                cruces["S1"].append((fin - sectores[2] - sectores[1], vuelta))
    for pasos in cruces.values():
        pasos.sort(key=lambda p: p[0])
        for (antes, lider), (ahora, seguidor) in zip(pasos, pasos[1:]):
            if lider.piloto != seguidor.piloto:
                gap = round(ahora - antes, 3)
                if seguidor.gap is None or gap < seguidor.gap:
                    seguidor.gap = gap
    for v in vueltas:
        if v.gap is not None and v.gap <= 1:
            v.motivos.append("trafico")
    return vueltas


class Modelo:
    """Ajuste conjunto con efectos de equipo y piloto regularizados por sector."""

    def __init__(self, entrenamiento, equipos):
        self.equipos = equipos
        self.pilotos = sorted(equipos)
        self.escuderias = sorted(set(equipos.values()))
        self.muestras = [v for v in entrenamiento if not v.motivos]
        self.disponibles = {v.compuesto for v in self.muestras}
        if not self.muestras:
            raise ValueError("Se necesitan vueltas limpias de entrenamiento.")
        x = np.array(
            [
                self.factores(v.piloto, v.compuesto, v.edad, v.numero)
                for v in self.muestras
            ]
        )
        y = np.array([v.sectores for v in self.muestras])
        # Escalas de diez vueltas. El intercepto queda libre. Los efectos escasos
        # se acercan al valor común y un piloto sin datos hereda el de su equipo.
        penal = np.diag(
            [0, 0.3, 1, 1, 1, 3, 3]
            + [2] * len(self.escuderias)
            + [5, 12, 12, 20] * len(self.pilotos)
        )
        pesos = np.ones(len(y))
        for _ in range(4):
            xtw = x.T * pesos
            self.coef = np.linalg.solve(xtw @ x + penal, xtw @ y)
            resid = y - x @ self.coef
            pesos = 1 / np.maximum(1, np.max(abs(resid), axis=1) / 0.6)
        self.residuos = resid
        self.y = y

    def factores(self, piloto, compuesto, edad, vuelta):
        if piloto not in self.equipos or compuesto not in COMPUESTOS:
            raise ValueError("Piloto o compuesto desconocido.")
        if not (1 <= vuelta <= 53 and edad >= 0):
            raise ValueError(
                "Se requiere una vuelta de carrera y edad de neumático válida."
            )
        # Sin observaciones del blando se usa el medio (compuesto adyacente).
        goma = (
            "MEDIUM"
            if compuesto == "SOFT" and compuesto not in self.disponibles
            else compuesto
        )
        duro, blando = int(goma == "HARD"), int(goma == "SOFT")
        e = edad / 10
        return [
            1,
            (vuelta - 1) / 10,
            duro,
            blando,
            e,
            duro * e,
            blando * e,
            *(int(self.equipos[piloto] == t) for t in self.escuderias),
            *(
                valor if piloto == p else 0
                for p in self.pilotos
                for valor in (1, duro, blando, e)
            ),
        ]

    def predecir(self, piloto, compuesto, edad, vuelta):
        return np.asarray(self.factores(piloto, compuesto, edad, vuelta)) @ self.coef

    def referencia(self, compuesto):
        muestra = self.y[[v.compuesto == compuesto for v in self.muestras]]
        return np.median(muestra if len(muestra) else self.y, axis=0)

    def residuos_para(self, piloto, compuesto):
        grupos = [
            [
                i
                for i, v in enumerate(self.muestras)
                if v.piloto == piloto and v.compuesto == compuesto
            ],
            [
                i
                for i, v in enumerate(self.muestras)
                if v.equipo == self.equipos[piloto] and v.compuesto == compuesto
            ],
            [i for i, v in enumerate(self.muestras) if v.compuesto == compuesto],
        ]
        grupo = next((g for g in grupos if len(g) >= 5), range(len(self.muestras)))
        residuos = self.residuos[grupo]
        return residuos - residuos.mean(axis=0)

    def simular(self, piloto, compuesto, edad, vuelta, rng):
        """Sortea los tres residuos de la misma vuelta; rng controla la semilla."""
        residuos = self.residuos_para(piloto, compuesto)
        return (
            self.predecir(piloto, compuesto, edad, vuelta)
            + residuos[int(rng.random() * len(residuos))]
        )


def ajustar():
    vueltas = leer_vueltas()
    return Modelo(vueltas, {v.piloto: v.equipo for v in vueltas})


def consultar_ritmo():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("piloto", help="Código de tres letras, por ejemplo VER")
    parser.add_argument("compuesto", choices=COMPUESTOS)
    parser.add_argument("edad", type=int, help="Vueltas previas del neumático")
    parser.add_argument("vuelta", type=int)
    parser.add_argument("--semilla", type=int, default=42)
    args = parser.parse_args()
    modelo = ajustar()
    caso = (args.piloto.upper(), args.compuesto, args.edad, args.vuelta)
    try:
        esperada = modelo.predecir(*caso)
        muestra = modelo.simular(*caso, CongruencialLineal(args.semilla))
    except ValueError as exc:
        parser.error(str(exc))
    propias = [
        v for v in modelo.muestras if v.piloto == caso[0] and v.compuesto == caso[1]
    ]
    print("Vueltas limpias de ese piloto y compuesto:", len(propias))
    if propias:
        print(
            "Edad observada:",
            min(v.edad for v in propias),
            "a",
            max(v.edad for v in propias),
        )
    else:
        print("Estimación con efectos compartidos de piloto, equipo y parrilla.")
    for nombre, sectores in [("Esperada", esperada), ("Simulada", muestra)]:
        print(
            nombre,
            "S1/S2/S3",
            " / ".join(f"{s:.3f}" for s in sectores),
            f"· vuelta {sum(sectores):.3f} s",
        )


def mostrar():
    """Explica una vuelta libre de paradas con el sorteo que usó el motor."""
    from .competicion import base, disputar
    from .sorteos import Sorteos

    sorteos = Sorteos(SEMILLA_DEMO, base().inscritos)
    carrera = disputar(sorteos)
    piloto, vuelta = "LEC", 2
    pasos = [
        c for c in carrera["cruces"] if c["piloto"] == piloto and c["vuelta"] == vuelta
    ]
    primero = pasos[0]
    goma, edad = primero["compuesto"], primero["edad"]
    modelo = base().modelo
    estimacion = modelo.predecir(piloto, goma, edad, vuelta)
    residuos = base().residuos[piloto, goma]
    u = sorteos.conduccion[piloto][vuelta - 1].residuo
    indice = int(u * len(residuos))
    print(f"6. Ritmo | {piloto} en la vuelta {vuelta} | Tiempos en segundos")
    print(f"Neumático {goma}, edad {edad}. El modelo estima tres tiempos por vuelta.")
    print(
        "El residuo es la variación respecto al tiempo estimado en los datos históricos."
    )
    print(f"U = {u:.9f}. Se usa la muestra de índice {indice} entre {len(residuos)}.")
    print()
    print("Sector   Estimación   Variación   Ritmo libre   Parcial final    Reloj")
    for paso, pred, variacion in zip(pasos, estimacion, residuos[indice], strict=True):
        print(
            f"  S{paso['sector']}    {pred:10.5f}  {variacion:+10.5f}   {pred+variacion:10.3f}"
            f"    {paso['parcial_ms']/1000:10.3f}    {paso['reloj_ms']/1000:7.3f}"
        )
    total = sum(p["parcial_ms"] for p in pasos)
    print(
        f"Tiempo de vuelta = {total/1000:.3f} s. Reloj acumulado = {pasos[-1]['reloj_ms']/1000:.3f} s."
    )
    print("El motor ajusta el ritmo libre por tráfico, incidentes y paradas.")


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 1:
        mostrar()
    else:
        consultar_ritmo()
