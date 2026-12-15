"""Interfaz de consola: python -m backend.pitwall --help."""

import argparse

from .simulacion import Compuesto, Configuracion, Pista, simular_carrera


def leer_parada(texto: str) -> tuple[int, Compuesto]:
    try:
        vuelta, compuesto = texto.split(":")
        return int(vuelta), Compuesto(compuesto)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Usa VUELTA:seco o VUELTA:intermedio.") from exc


def main():
    parser = argparse.ArgumentParser(description="Simula una carrera de F1 simulador por sectores.")
    parser.add_argument("--semilla", type=int, default=42, help="Entero reproducible (42).")
    parser.add_argument("--vueltas", type=int, default=30, help="Distancia de carrera (30).")
    parser.add_argument("--tasa-incidentes", type=float, default=0.15, help="Incidentes/vuelta (0.15).")
    parser.add_argument("--pista", type=Pista, choices=list(Pista), default=Pista.SECA)
    parser.add_argument("--compuesto", type=Compuesto, choices=list(Compuesto), default=Compuesto.SECO)
    parser.add_argument(
        "--parada", type=leer_parada, action="append", default=[], metavar="VUELTA:COMPUESTO",
        help="Monta el nuevo juego al final de la vuelta. Repetible; por defecto se sigue en pista.",
    )
    args = parser.parse_args()
    estrategia = dict(args.parada)
    if len(estrategia) != len(args.parada):
        parser.error("Sólo se admite una parada por vuelta.")
    try:
        config = Configuracion(args.vueltas, args.tasa_incidentes, args.pista, args.compuesto)
        vueltas = simular_carrera(config, estrategia, args.semilla)
    except ValueError as exc:
        parser.error(str(exc))

    print(f"Semilla {args.semilla} | {config.vueltas} vueltas | {config.tasa_incidentes:g} incidentes/vuelta")
    print("Vta Pista   Compuesto    Edad Leves Graves      S1      S2      S3   Pits Monta al final  Vuelta(s) Acumulado(s)")
    for v in vueltas:
        sectores = " ".join(f"{s:7.3f}" for s in v.sectores_s)
        print(
            f"{v.numero:3} {v.pista:7} {v.compuesto:11} {v.edad:4} {v.leves:5} {v.graves:6} "
            f"{sectores} {v.transito_s + v.servicio_s:6.3f} {v.monta_al_final or '-':14} "
            f"{v.tiempo_s:9.3f} {v.acumulado_s:12.3f}"
        )
    print(f"Meta: {vueltas[-1].acumulado_s:.3f} s")


if __name__ == "__main__":
    main()
