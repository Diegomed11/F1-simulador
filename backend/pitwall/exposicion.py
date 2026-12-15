"""Recorrido de consola de F1 simulador. Avanza con Enter o usa --todo."""

import argparse
import sys

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from . import (
    api,
    competicion,
    fiabilidad,
    markov,
    poisson,
    procesos,
    ritmo_seco,
    sorteos,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--todo",
        action="store_true",
        help="Imprimir sin pausas, incluidas las 20 matrices.",
    )
    args = parser.parse_args()
    pausar = not args.todo and sys.stdin.isatty()
    pasos = [
        ("procesos.py", procesos.mostrar),
        ("poisson.py", poisson.mostrar),
        ("sorteos.py", sorteos.mostrar),
        ("fiabilidad.py | Probabilidades", fiabilidad.mostrar_probabilidades),
        (
            "fiabilidad.py | Matriz de PER" if pausar else "fiabilidad.py | Matrices",
            lambda: fiabilidad.mostrar_matrices("PER" if pausar else None),
        ),
        ("markov.py", markov.mostrar),
        ("ritmo_seco.py", ritmo_seco.mostrar),
        ("competicion.py | Cruces", competicion.mostrar_cruces),
        ("competicion.py | Clasificación", competicion.mostrar_clasificacion),
        ("api.py", api.mostrar),
    ]
    print("F1 simulador | Monza 2024 | De la semilla a la meta")
    for i, (archivo, mostrar) in enumerate(pasos):
        if pausar and i:
            try:
                respuesta = input(
                    f"\nEnter para seguir con {archivo} o Q para salir > "
                )
            except (EOFError, KeyboardInterrupt):
                break
            if respuesta.strip().lower() == "q":
                break
        print(f"\n--- {archivo} ---")
        mostrar()


if __name__ == "__main__":
    main()
