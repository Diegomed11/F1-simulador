"""Punto de decisión portable. El historial hasta el corte se verifica al cargarlo."""

from dataclasses import asdict, dataclass

from .simulacion import (
    Compuesto, Configuracion, Escenario, EstadoCarrera, Pista, generar_escenario, simular_tramo,
)

VERSION_MODELO = "pitwall-2.0"


@dataclass(frozen=True)
class PuntoGuardado:
    config: Configuracion
    semilla_carrera: int
    paradas: tuple[tuple[int, Compuesto], ...]
    estado: EstadoCarrera

    def como_dict(self) -> dict:
        return {
            "modelo": VERSION_MODELO, "configuracion": asdict(self.config),
            "semilla_carrera": self.semilla_carrera, "paradas_anteriores": list(self.paradas),
            "estado": asdict(self.estado),
        }


def crear_punto(config: Configuracion, semilla: int, vuelta: int,
                paradas: dict[int, Compuesto] | None = None) -> PuntoGuardado:
    if type(vuelta) is not int or not 1 <= vuelta <= config.vueltas:
        raise ValueError("El punto de decisión debe estar dentro de la carrera.")
    inicial = EstadoCarrera.salida(config)
    prefijo = generar_escenario(config, inicial.pista, vuelta - 1, semilla)
    previas = paradas or {}
    observado, _ = simular_tramo(inicial, prefijo, previas)
    return PuntoGuardado(config, semilla, tuple(sorted(previas.items())), observado)


def leer_punto(datos: dict) -> PuntoGuardado:
    if not isinstance(datos, dict) or datos.get("modelo") != VERSION_MODELO:
        raise ValueError("Versión de modelo o formato de estado incompatible.")
    parametros = datos["configuracion"].copy()
    parametros["pista_inicial"] = Pista(parametros["pista_inicial"])
    parametros["compuesto_inicial"] = Compuesto(parametros["compuesto_inicial"])
    parametros["matriz"] = tuple(tuple(fila) for fila in parametros["matriz"])
    paradas = {n: Compuesto(c) for n, c in datos["paradas_anteriores"]}
    if len(paradas) != len(datos["paradas_anteriores"]):
        raise ValueError("El estado contiene paradas duplicadas.")
    punto = crear_punto(Configuracion(**parametros), datos["semilla_carrera"],
                        datos["estado"]["vuelta"], paradas)
    if asdict(punto.estado) != datos["estado"]:
        raise ValueError("El estado guardado no concuerda con el historial y su semilla.")
    return punto


def reanudar_referencia(punto: PuntoGuardado, estrategia: dict[int, Compuesto]):
    """Reconstruye el futuro original con los flujos del hito 1 y los servicios ya consumidos."""
    config, estado = punto.config, punto.estado
    original = generar_escenario(config, config.pista_inicial, config.vueltas, punto.semilla_carrera)
    resto = Escenario(original.vueltas[estado.vuelta - 1:], original.servicios_s[estado.paradas_previas:])
    return simular_tramo(estado, resto, estrategia)[1]
