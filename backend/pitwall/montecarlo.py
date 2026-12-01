"""Experimento emparejado y exportación del informe del hito 2."""

import argparse
import csv
from dataclasses import asdict, dataclass
import json
from math import sqrt
from pathlib import Path
import platform
from statistics import mean, stdev
from tempfile import TemporaryDirectory

import numpy as np

from .estado import PuntoGuardado, crear_punto, leer_punto
from .simulacion import Compuesto, Configuracion, generar_escenario, simular_tramo


@dataclass(frozen=True)
class Par:
    repeticion: int
    tiempo_a_s: float
    tiempo_b_s: float
    delta_s: float


def comparar(punto: PuntoGuardado, parada_a: int, parada_b: int, repeticiones: int,
             semilla_mc: int) -> list[Par]:
    """Cada hija fija un entorno compartido y una muestra común por número de parada."""
    if type(repeticiones) is not int or repeticiones < 2:
        raise ValueError("Se necesitan al menos dos repeticiones para estimar la incertidumbre.")
    if type(semilla_mc) is not int or semilla_mc < 0:
        raise ValueError("La semilla Monte Carlo debe ser un entero no negativo.")
    estado = punto.estado
    for parada in (parada_a, parada_b):
        if type(parada) is not int or not estado.vuelta <= parada <= punto.config.vueltas:
            raise ValueError("La parada debe estar entre el punto de decisión y la meta.")
    longitud = punto.config.vueltas - estado.vuelta + 1
    a, b = {parada_a: Compuesto.INTERMEDIO}, {parada_b: Compuesto.INTERMEDIO}
    pares = []
    for i, hija in enumerate(np.random.SeedSequence(semilla_mc).spawn(repeticiones), start=1):
        futuro = generar_escenario(punto.config, estado.pista, longitud, hija)
        meta_a = simular_tramo(estado, futuro, a)[0].acumulado_s
        meta_b = simular_tramo(estado, futuro, b)[0].acumulado_s
        pares.append(Par(i, meta_a, meta_b, round(meta_a - meta_b, 3)))
    return pares


def resumir(pares: list[Par]) -> dict:
    diferencias = [par.delta_s for par in pares]
    promedio = mean(diferencias)
    margen = 1.96 * stdev(diferencias) / sqrt(len(pares))
    frecuencias = {
        "gana_a": sum(d < 0 for d in diferencias),
        "gana_b": sum(d > 0 for d in diferencias),
        "empate": diferencias.count(0),
    }
    return {
        "tiempo_medio_a_s": mean(p.tiempo_a_s for p in pares),
        "tiempo_medio_b_s": mean(p.tiempo_b_s for p in pares),
        "delta_medio_s": promedio, "ic95_media_s": [promedio - margen, promedio + margen],
        "conteos": frecuencias,
        "proporciones": {k: v / len(pares) for k, v in frecuencias.items()},
    }


def escribir_json(ruta: Path, datos: dict):
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def exportar(destino: Path, punto: PuntoGuardado, parada_a: int, parada_b: int,
             repeticiones: int, semilla_mc: int) -> dict:
    from matplotlib.figure import Figure

    if destino.exists():
        raise ValueError(f"La carpeta de resultados ya existe. Elige una ruta nueva: {destino}")
    pares = comparar(punto, parada_a, parada_b, repeticiones, semilla_mc)
    resumen = resumir(pares)
    informe = {
        "punto": punto.como_dict(),
        "experimento": {"parada_a": parada_a, "parada_b": parada_b, "compuesto": "intermedio",
                        "repeticiones": repeticiones, "semilla_mc": semilla_mc},
        "entorno": {"python": platform.python_version(), "numpy": np.__version__},
        "resumen": resumen,
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    # Publicar los tres archivos juntos sólo cuando el informe esté completo.
    with TemporaryDirectory(dir=destino.parent) as temporal:
        carpeta = Path(temporal) / "informe"
        carpeta.mkdir()
        escribir_json(carpeta / "resumen.json", informe)
        with (carpeta / "pares.csv").open("w", newline="", encoding="utf-8") as archivo:
            tabla = csv.DictWriter(archivo, fieldnames=list(asdict(pares[0])))
            tabla.writeheader()
            tabla.writerows(asdict(par) for par in pares)
        figura = Figure(figsize=(8, 4.5), layout="constrained")
        eje = figura.subplots()
        eje.hist([p.delta_s for p in pares], bins=32, color="#236791")
        eje.axvline(0, color="#333333", linestyle="--", label="Mismo tiempo")
        eje.axvline(resumen["delta_medio_s"], color="#b64021", label="Diferencia media")
        eje.set(title=f"Parar en la vuelta {parada_a} o en la {parada_b} · {repeticiones:,} futuros",
                xlabel=f"Tiempo total parando en la {parada_a} menos tiempo total parando en la {parada_b} (s)",
                ylabel="Número de futuros")
        eje.legend()
        figura.savefig(carpeta / "diferencias.png", dpi=140)
        carpeta.rename(destino)
    return resumen


def main():
    parser = argparse.ArgumentParser(description="Guarda la carrera y compara dos estrategias de pits.")
    modos = parser.add_subparsers(dest="modo", required=True)
    guardar = modos.add_parser("guardar", help="Guarda el inicio de la vuelta observada (sin paradas previas).")
    guardar.add_argument("archivo", type=Path)
    guardar.add_argument("--semilla-carrera", type=int, default=42)
    guardar.add_argument("--vuelta", type=int, default=18)
    comparar_cli = modos.add_parser("comparar", help="Genera pares, estadísticas e histograma.")
    comparar_cli.add_argument("estado", type=Path)
    comparar_cli.add_argument("salida", type=Path, help="Carpeta nueva para la exportación.")
    comparar_cli.add_argument("--parada-a", type=int, default=18)
    comparar_cli.add_argument("--parada-b", type=int, default=20)
    comparar_cli.add_argument("--repeticiones", type=int, default=5000)
    comparar_cli.add_argument("--semilla-mc", type=int, default=2026)
    args = parser.parse_args()
    try:
        if args.modo == "guardar":
            punto = crear_punto(Configuracion(), args.semilla_carrera, args.vuelta)
            if args.archivo.exists():
                raise ValueError("El archivo de estado ya existe. Elige otro nombre.")
            args.archivo.parent.mkdir(parents=True, exist_ok=True)
            escribir_json(args.archivo, punto.como_dict())
            print(f"Guardado inicio de vuelta {punto.estado.vuelta} ({punto.estado.pista}) en {args.archivo}")
        else:
            punto = leer_punto(json.loads(args.estado.read_text(encoding="utf-8")))
            resumen = exportar(args.salida, punto, args.parada_a, args.parada_b,
                               args.repeticiones, args.semilla_mc)
            print(f"A: pits en {args.parada_a} | B: pits en {args.parada_b} | {args.repeticiones} pares")
            inferior, superior = resumen["ic95_media_s"]
            print(f"Media A - B: {resumen['delta_medio_s']:.3f} s (IC 95 %: {inferior:.3f} a {superior:.3f} s)")
            print(" | ".join(f"{k}: {v:.2%}" for k, v in resumen["proporciones"].items()))
            print(f"Archivos en {args.salida}")
    except (ValueError, TypeError, KeyError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
