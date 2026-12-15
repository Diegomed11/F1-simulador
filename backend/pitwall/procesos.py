"""Variables discretas de la carrera. La misma tabla alimenta el motor y la demostración."""

from bisect import bisect_right
from dataclasses import dataclass, field
from enum import IntEnum
from math import exp, isfinite


SEMILLA_DEMO = 949531


@dataclass
class CongruencialLineal:
    """Adaptación de Random.random y LinearCongruentialGenerator de la práctica."""

    semilla: int
    estado: int = field(init=False)
    a = 1664525
    c = 1013904223
    m = 2**32

    def __post_init__(self):
        if type(self.semilla) is not int or not 0 <= self.semilla < self.m:
            raise ValueError("La semilla debe ser un entero de 32 bits sin signo.")
        self.estado = self.semilla

    def next_int(self) -> int:
        self.estado = (self.a * self.estado + self.c) % self.m
        return self.estado

    def random(self) -> float:
        return self.next_int() / self.m


def validar_uniforme(u: float) -> None:
    if not 0 <= u < 1:
        raise ValueError("Se requiere un uniforme en [0, 1).")


@dataclass(frozen=True)
class Bernoulli:
    """Inversa de la práctica. Recibe el uniforme para poder mostrarlo después."""

    p: float

    def __post_init__(self):
        if not 0 <= self.p <= 1:
            raise ValueError("La probabilidad debe estar entre 0 y 1.")

    def sample(self, u: float) -> int:
        validar_uniforme(u)
        return 0 if u < 1 - self.p else 1


@dataclass(frozen=True)
class Intervalo:
    k: int
    probabilidad: float
    desde: float
    hasta: float


class Poisson:
    """Incremento por vuelta del líder. Inversión de F(k) con intervalos [desde, hasta)."""

    def __init__(self, tasa: float):
        if not isfinite(tasa) or not 0 <= tasa <= 10:
            raise ValueError(
                "Esta tabla de incidentes admite tasas de 0 a 10 por vuelta."
            )
        self.tasa = tasa
        filas = []
        k, acumulada, masa = 0, 0.0, exp(-tasa)
        # Al superar el mayor U de 32 bits ya no hay otro resultado representable.
        maximo = 1 - 1 / CongruencialLineal.m
        while acumulada <= maximo:
            superior = min(1.0, acumulada + masa)
            filas.append(Intervalo(k, masa, acumulada, superior))
            acumulada = superior
            k += 1
            masa *= tasa / k
        self.tabla = tuple(filas)
        self._limites = tuple(f.hasta for f in self.tabla)

    def sample(self, u: float) -> int:
        validar_uniforme(u)
        if u > 1 - 1 / CongruencialLineal.m:
            raise ValueError("El uniforme excede la resolución del generador.")
        return bisect_right(self._limites, u)


class Estado(IntEnum):
    OPERATIVO = 0
    RETIRADO = 1


class CadenaMarkov:
    """Una transición por vuelta propia. Los accidentes se gestionan fuera de la cadena."""

    def __init__(self, p: float):
        self.filas = (Bernoulli(p), Bernoulli(1.0))
        self.matriz = tuple((1 - fila.p, fila.p) for fila in self.filas)
        self.estado = Estado.OPERATIVO

    def avanzar(self, u: float) -> Estado:
        self.estado = Estado(self.filas[self.estado].sample(u))
        return self.estado


def mostrar():
    rng = CongruencialLineal(SEMILLA_DEMO)
    print("1. Generador congruencial lineal | Práctica de clase")
    print(f"Semilla X0 = {rng.semilla}")
    print(f"X siguiente = ({rng.a} * X anterior + {rng.c}) mod {rng.m}")
    print(f"U = X siguiente / {rng.m}")
    print()
    print(" Paso      X anterior     X siguiente       U")
    for n in range(1, 5):
        previo = rng.estado
        u = rng.random()
        print(f"{n:4}    {previo:12}    {rng.estado:12}      {u:.9f}")
    print("Salida para poisson.py | Un uniforme en [0, 1) por vuelta del líder.")


if __name__ == "__main__":
    mostrar()
