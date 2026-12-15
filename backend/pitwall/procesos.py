"""Interfaz común de los modelos para los programas que importan pitwall.procesos."""

from .generador import Bernoulli, CongruencialLineal, SEMILLA_DEMO, validar_uniforme
from .markov import CadenaMarkov, Estado
from .poisson import Intervalo, Poisson

__all__ = [
    "Bernoulli",
    "CadenaMarkov",
    "CongruencialLineal",
    "Estado",
    "Intervalo",
    "Poisson",
    "SEMILLA_DEMO",
    "validar_uniforme",
]
