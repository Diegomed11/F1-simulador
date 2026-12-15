"""Secuencia reproducible y registro de los sorteos realmente aplicados en pista."""

from dataclasses import asdict, dataclass

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from .generador import Bernoulli, CongruencialLineal, SEMILLA_DEMO
from .markov import CadenaMarkov, Estado
from .poisson import INCIDENTES

VUELTAS = 53
GRAVEDAD = Bernoulli(0.25)


@dataclass(frozen=True)
class Conduccion:
    residuo: float
    duelos: tuple[float, float, float]
    servicio: float


@dataclass(frozen=True)
class Seleccion:
    """Participantes elegibles en el momento de un impacto."""

    u: float
    candidatos: tuple[str, ...]

    @property
    def indice(self) -> int:
        return int(self.u * len(self.candidatos))

    @property
    def piloto(self) -> str:
        return self.candidatos[self.indice]


class Sorteos:
    """Un solo generador por carrera, con bloques de tamaño fijo por proceso.

    Cada piloto conserva sus uniformes incluso cuando otro coche abandona.
    Reservar un número no implica observar una transición.
    """

    def __init__(self, semilla, inscritos):
        rng = CongruencialLineal(semilla)
        self.semilla = semilla
        self.pista = [rng.random() for _ in range(VUELTAS)]
        parrilla = sorted(inscritos, key=lambda p: inscritos[p]["cajon"])
        self.mecanica = [{p: rng.random() for p in parrilla} for _ in range(VUELTAS)]
        self.cadenas = {p: CadenaMarkov(inscritos[p]["riesgo"]) for p in parrilla}
        self.historial = {p: [] for p in parrilla}
        self.ambiente = []
        self.incidentes = []
        self.impactos = []
        self.selecciones: dict[tuple[int, int], Seleccion] = {}
        for u in self.pista:
            cantidad = INCIDENTES.sample(u)
            self.incidentes.append(
                [(rng.random(), rng.random()) for _ in range(cantidad)]
            )
        self.conduccion = {
            p: [
                Conduccion(
                    rng.random(),
                    (rng.random(), rng.random(), rng.random()),
                    rng.random(),
                )
                for _ in range(VUELTAS)
            ]
            for p in parrilla
        }
        self.causas = {p: rng.random() for p in parrilla}

    def abrir_vuelta(self, vuelta: int, ms: int, disponibles: list[str]) -> list[str]:
        """Marca la gravedad de cada incidente y asigna impactos sin reemplazo."""
        muestras = self.incidentes[vuelta - 1]
        afectados = []
        gravedad = []
        candidatos = sorted(disponibles)
        for numero, (u, objetivo) in enumerate(muestras):
            grave = GRAVEDAD.sample(u)
            gravedad.append(dict(u=u, grave=bool(grave)))
            if grave and candidatos:
                seleccion = Seleccion(objetivo, tuple(candidatos))
                self.selecciones[vuelta, numero] = seleccion
                piloto = candidatos.pop(seleccion.indice)
                afectados.append(piloto)
                self.impactos.append(dict(reloj_ms=ms, piloto=piloto))
        graves = sum(g["grave"] for g in gravedad)
        self.ambiente.append(
            dict(
                vuelta=vuelta,
                reloj_ms=ms,
                u=self.pista[vuelta - 1],
                leves=len(muestras) - graves,
                graves=graves,
                gravedad=gravedad,
            )
        )
        return afectados

    def averia(self, piloto: str, vuelta: int, ms: int) -> bool:
        cadena = self.cadenas[piloto]
        u = self.mecanica[vuelta - 1][piloto]
        anterior = cadena.estado
        siguiente = cadena.avanzar(u)
        self.historial[piloto].append(
            dict(
                vuelta=vuelta,
                reloj_ms=ms,
                u=u,
                origen=int(anterior),
                destino=int(siguiente),
            )
        )
        return siguiente == Estado.RETIRADO

    def informe(self):
        return dict(
            semilla=self.semilla,
            generador=dict(
                a=CongruencialLineal.a, c=CongruencialLineal.c, m=CongruencialLineal.m
            ),
            tasa_incidentes=INCIDENTES.tasa,
            prob_grave=GRAVEDAD.p,
            poisson=[asdict(f) for f in INCIDENTES.tabla],
            ambiente=self.ambiente,
            markov={
                p: dict(matriz=cadena.matriz, pasos=self.historial[p])
                for p, cadena in self.cadenas.items()
            },
        )


def mostrar():
    from .competicion import base, disputar

    sorteos = Sorteos(SEMILLA_DEMO, base().inscritos)
    carrera = disputar(sorteos)
    print(f"3. Bernoulli y selección del piloto | Semilla {carrera['semilla']}")
    print(
        f"Probabilidad de gravedad = {GRAVEDAD.p:.0%}. Grave si U >= {1-GRAVEDAD.p:.2f}."
    )
    print("Cada incidente leve afecta el ritmo general. El grave sortea un coche.")
    print()
    print("Vuelta     U gravedad     Tipo       U piloto     Activos  Índice  Coche")
    for fila in carrera["ambiente"]:
        for numero, g in enumerate(fila["gravedad"]):
            inicio = f"{fila['vuelta']:5}      {g['u']:.9f}"
            if not g["grave"]:
                print(f"{inicio}    Leve            -          -       -      -")
                continue
            seleccion = sorteos.selecciones.get((fila["vuelta"], numero))
            if seleccion is None:
                print(f"{inicio}    Grave sin coches disponibles")
                continue
            print(
                f"{inicio}    Grave    {seleccion.u:.9f}    {len(seleccion.candidatos):3}"
                f"     {seleccion.indice:3}     {seleccion.piloto}"
            )
    if sorteos.selecciones:
        primera = next(iter(sorteos.selecciones.values()))
        print()
        print("Primer choque | Códigos en orden alfabético, desde el índice 0")
        print(" ".join(primera.candidatos))
        print(
            f"int({primera.u:.9f} * {len(primera.candidatos)}) = "
            f"{primera.indice}  ->  {primera.piloto}"
        )
    print("El coche elegido se excluye de los siguientes sorteos de esa vuelta.")


if __name__ == "__main__":
    mostrar()
