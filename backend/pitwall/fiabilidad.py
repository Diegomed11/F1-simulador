"""Riesgo mecánico por inscripción de Monza a partir de las rondas previas."""

from collections import Counter
from statistics import median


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
