"""Cadena de Markov para el estado mecánico de cada coche."""

from enum import IntEnum

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from .generador import Bernoulli, SEMILLA_DEMO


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


def mostrar(piloto="PER"):
    from .competicion import correr

    carrera = correr(SEMILLA_DEMO)
    registro = carrera["markov"][piloto]
    umbral, riesgo = registro["matriz"][Estado.OPERATIVO]
    pasos = registro["pasos"]
    print(f"5. Markov | {piloto} | Semilla {carrera['semilla']}")
    print(f"Riesgo por vuelta propia = {riesgo:.7%}. Si U < {umbral:.9f}, continúa.")
    print(" Vuelta   Reloj (s)      U            Origen        Destino")
    for f in pasos:
        antes = Estado(f["origen"]).name
        despues = Estado(f["destino"]).name
        print(
            f"{f['vuelta']:5}    {f['reloj_ms']/1000:9.3f}    {f['u']:.9f}    "
            f"{antes:12}  {despues}"
        )
    causa = carrera["resultado"][piloto]["causa_retiro"]
    if causa == "accidente":
        print("Un choque interrumpió la cadena. No se cuenta como avería.")
    elif causa == "averia_mecanica":
        print("Avería. RETIRADO es absorbente. El motor deja de programar sectores.")
    else:
        print("El coche llegó a meta sin avería.")
    print(
        f"Sin choques, probabilidad de seguir operativo tras {len(pasos)} pasos "
        f"= (1-p)^{len(pasos)} = {umbral**len(pasos):.6%}."
    )


if __name__ == "__main__":
    from .consola import piloto_elegido

    mostrar(piloto_elegido("PER"))
