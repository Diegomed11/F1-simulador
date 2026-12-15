"""Riesgo mecánico por inscripción de Monza a partir de las rondas previas."""

from collections import Counter
from statistics import median


if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

PILOTOS_F1DB = {
    "ALB": "alexander-albon",
    "ALO": "fernando-alonso",
    "BOT": "valtteri-bottas",
    "COL": "franco-colapinto",
    "GAS": "pierre-gasly",
    "HAM": "lewis-hamilton",
    "HUL": "nico-hulkenberg",
    "LEC": "charles-leclerc",
    "MAG": "kevin-magnussen",
    "NOR": "lando-norris",
    "OCO": "esteban-ocon",
    "PER": "sergio-perez",
    "PIA": "oscar-piastri",
    "RIC": "daniel-ricciardo",
    "RUS": "george-russell",
    "SAI": "carlos-sainz-jr",
    "STR": "lance-stroll",
    "TSU": "yuki-tsunoda",
    "VER": "max-verstappen",
    "ZHO": "guanyu-zhou",
}


def estimar_por_coche(equipos, participaciones):
    """Combina inscripción, resto del constructor y resto de la parrilla."""
    return estimar_inscripciones(
        {p: (equipo, PILOTOS_F1DB[p]) for p, equipo in equipos.items()}, participaciones
    )


def estimar_inscripciones(inscripciones, participaciones):
    fallas, exposicion = Counter(), Counter()
    fallas_equipo, exposicion_equipo = Counter(), Counter()
    for fila in participaciones:
        if fila["categoria"] == "sin_salida":
            continue
        equipo = fila["equipo"]
        coche = (equipo, fila["piloto"])
        averia = int(fila["categoria"] == "averia")
        vueltas_en_riesgo = int(fila["vueltas_completadas"]) + averia
        fallas[coche] += averia
        exposicion[coche] += vueltas_en_riesgo
        fallas_equipo[equipo] += averia
        exposicion_equipo[equipo] += vueltas_en_riesgo

    # Peso de regularización: exposición mediana por inscripción en la muestra.
    k = median(n for n in exposicion.values() if n > 0)
    total_fallas, total_vueltas = fallas.total(), exposicion.total()
    perfiles = {}
    for piloto, coche in inscripciones.items():
        equipo = coche[0]
        f, n = fallas[coche], exposicion[coche]
        f_equipo, n_equipo = fallas_equipo[equipo], exposicion_equipo[equipo]
        p_resto = (total_fallas - f_equipo) / (total_vueltas - n_equipo)
        # Excluir la inscripción al estimar su referencia evita contarla dos veces.
        p_equipo = (f_equipo - f + k * p_resto) / (n_equipo - n + k)
        perfiles[piloto] = dict(
            fallas_previas=f,
            vueltas_en_riesgo_previas=n,
            p_averia_estimada=(f + k * p_equipo) / (n + k),
        )
    return perfiles


def participantes(piloto):
    from .competicion import base

    inscritos = base().inscritos
    pilotos = (
        [piloto] if piloto else sorted(inscritos, key=lambda p: inscritos[p]["cajon"])
    )
    for p in pilotos:
        yield p, inscritos[p]


def mostrar_probabilidades(piloto=None):
    from .competicion import FACTOR_AVERIAS
    from .parrilla import cargar_vueltas, perfiles_mecanicos

    perfiles = perfiles_mecanicos(cargar_vueltas())
    print("4. Fiabilidad mecánica por vuelta | Monza 2024")
    print(
        "Datos de las rondas 1 a 15. La estimación combina piloto, equipo y parrilla."
    )
    print("Exposición = vueltas en riesgo. Base = probabilidad estimada de avería.")
    print(
        f"Avería demo = min(100%, Base x {FACTOR_AVERIAS}). Fiabilidad = 1 - P(avería demo)."
    )
    print()
    print("Piloto  Fallos  Exposición       Base  Avería demo  Fiabilidad")
    for p, coche in participantes(piloto):
        f = perfiles[p]
        riesgo = coche["riesgo"]
        print(
            f"{p:6}  {f['fallas_previas']:6}  {f['vueltas_en_riesgo_previas']:10}  "
            f"{f['p_averia_estimada']:10.6%}  {riesgo:10.6%}  {1-riesgo:11.6%}"
        )


def mostrar_matrices(piloto=None):
    from .procesos import CadenaMarkov

    print("Matrices de transición | Filas = estado actual, columnas = siguiente")
    print("Cada fila suma 1. Retirado por avería es un estado absorbente.")
    for p, coche in participantes(piloto):
        matriz = CadenaMarkov(coche["riesgo"]).matriz
        print()
        print(f"{p} | {PILOTOS_F1DB[p].replace('-', ' ').title()} | {coche['equipo']}")
        print("De / a          Operativo      Retirado")
        for nombre, (activo, retirado) in zip(("Operativo", "Retirado"), matriz):
            print(f"{nombre:12}  {activo:11.9f}   {retirado:11.9f}")
    print(
        "Salida para markov.py | Una matriz por coche para sortear cada vuelta propia."
    )


if __name__ == "__main__":
    from .consola import piloto_elegido

    piloto = piloto_elegido()
    mostrar_probabilidades(piloto)
    print()
    mostrar_matrices(piloto)
