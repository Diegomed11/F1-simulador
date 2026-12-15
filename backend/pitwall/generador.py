"""Generador congruencial y variable Bernoulli de la práctica de clase."""

from dataclasses import dataclass, field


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
