"""Cuenta inversiones de orden entre dos cruces de Monza. Uso: python -m backend.pitwall.orden_monza"""

import argparse
import csv
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

DATOS = Path(__file__).with_name("datos") / "monza_2024_vueltas.csv"


def milisegundos(valor):
    return int(Decimal(valor) * 1000)


def observaciones():
    # Una línea de cronometraje contiene el instante de paso de cada piloto
    # a la MISMA distancia de carrera. Así un doblaje no cuenta como posición ganada.
    pasos = defaultdict(dict)
    vueltas = {}
    with DATOS.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["completada"] != "1":
                continue
            n, piloto = int(r["vuelta"]), r["piloto"]
            fin = milisegundos(r["acumulado_pista_s"])
            vueltas[n, piloto] = r
            pasos[3 * n][piloto] = fin
            if r["s3"]:
                pasos[3 * n - 1][piloto] = fin - milisegundos(r["s3"])
                if r["s2"]:
                    pasos[3 * n - 2][piloto] = pasos[3 * n - 1][piloto] - milisegundos(
                        r["s2"]
                    )
    for linea, inicio in sorted(pasos.items()):
        n, sector = divmod(linea, 3)
        n += 1
        sector += 1
        if n == 1 or linea + 1 not in pasos:
            continue
        fin = pasos[linea + 1]
        orden = sorted(inicio, key=inicio.get)
        for delante, detras in zip(orden, orden[1:]):
            if delante not in fin or detras not in fin:
                continue
            gap = inicio[detras] - inicio[delante]
            cierre = fin[detras] - fin[delante]
            if gap == 0 or cierre == 0:
                continue
            par = [vueltas[n, p] for p in (delante, detras)]
            pits = any(r["entrada_pits"] == "1" or r["salida_pits"] == "1" for r in par)
            yield dict(
                vuelta=n,
                sector=sector,
                delante=delante,
                detras=detras,
                gap_inicio_ms=gap,
                gap_fin_ms=cierre,
                vuelta_de_pits=int(pits),
                inversion=int(cierre < 0),
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--csv", type=Path, help="Exportar todas las parejas observables"
    )
    args = parser.parse_args()
    filas = list(observaciones())
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as f:
            salida = csv.DictWriter(f, fieldnames=filas[0], lineterminator="\n")
            salida.writeheader()
            salida.writerows(filas)
    conteos = Counter(
        (f["sector"], f["inversion"])
        for f in filas
        if f["gap_inicio_ms"] <= 1000 and not f["vuelta_de_pits"]
    )
    for s in (1, 2, 3):
        print(
            f"S{s}: {conteos[s, 1]} inversiones / {conteos[s, 0] + conteos[s, 1]} parejas a 1 s o menos"
        )


if __name__ == "__main__":
    main()
