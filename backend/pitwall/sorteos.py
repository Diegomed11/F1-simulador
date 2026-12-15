"""Secuencia reproducible y registro de los sorteos realmente aplicados en pista."""

from dataclasses import asdict, dataclass

from .procesos import Bernoulli, CadenaMarkov, CongruencialLineal, Estado, Poisson

VUELTAS = 53
INCIDENTES = Poisson(0.20)
GRAVEDAD = Bernoulli(0.25)


@dataclass(frozen=True)
class Conduccion:
    residuo: float
    duelos: tuple[float, float, float]
    servicio: float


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
        for u, objetivo in muestras:
            grave = GRAVEDAD.sample(u)
            gravedad.append(dict(u=u, grave=bool(grave)))
            if grave and candidatos:
                piloto = candidatos.pop(int(objetivo * len(candidatos)))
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
