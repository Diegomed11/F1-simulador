"""Distribución para el número de incidentes por vuelta del líder."""

from bisect import bisect_right
from dataclasses import dataclass
from math import exp, isfinite

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from .generador import CongruencialLineal, SEMILLA_DEMO, validar_uniforme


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


INCIDENTES = Poisson(0.20)


def mostrar():
    from .sorteos import VUELTAS

    print("2. Poisson | Incidentes por vuelta del líder")
    print(
        f"Tasa = {INCIDENTES.tasa:.2f} por vuelta. Media en {VUELTAS} vueltas = "
        f"{VUELTAS * INCIDENTES.tasa:.2f} incidentes."
    )
    print("P(0) = exp(-tasa)      P(k) = P(k-1) * tasa / k")
    print("F(k) acumula las probabilidades hasta k. Se elige el primer k con U < F(k).")
    print()
    print(" k          P(N=k)             F(k)       Intervalo de U [desde, hasta)")
    for f in INCIDENTES.tabla:
        print(
            f"{f.k:2}  {f.probabilidad:14.11f}  {f.hasta:15.11f}       "
            f"[{f.desde:.11f}, {f.hasta:.11f})"
        )
    print("Límites redondeados. La última fila cubre el mayor U del generador.")
    print()
    rng = CongruencialLineal(SEMILLA_DEMO)
    print(f"Semilla {SEMILLA_DEMO} | Primeras cuatro vueltas y vueltas con incidentes")
    print(" Vuelta      U            k    Resultado")
    total = 0
    con_incidentes = 0
    for vuelta in range(1, VUELTAS + 1):
        u = rng.random()
        k = INCIDENTES.sample(u)
        total += k
        con_incidentes += int(k > 0)
        if vuelta > 4 and k == 0:
            continue
        resultado = "Sin incidentes" if k == 0 else "Determinar la gravedad"
        print(f"{vuelta:5}    {u:.9f}    {k:2}    {resultado}")
    print(
        f"Observado en {VUELTAS} vueltas | {total} incidentes en {con_incidentes} vueltas."
    )
    print("Salida para sorteos.py | k incidentes en la pista, aún sin piloto asignado.")


if __name__ == "__main__":
    mostrar()
