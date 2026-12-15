"""Motor de eventos discretos. Cada elemento de la cola es una entrada de sector."""

import heapq
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from statistics import median
from typing import NamedTuple

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from .parrilla import (
    Paso,
    cargar_vueltas,
    clasificar,
    parciales_reloj,
    perfiles_mecanicos,
    perdida_base,
)
from .ritmo_seco import Modelo, ajustar
from .sorteos import Sorteos, VUELTAS
from .trafico import calibrar, probabilidad

FACTOR_AVERIAS = 4


@dataclass
class Auto:
    goma: str
    edad: int
    vuelta: int = 1
    sector: int = 1
    siguiente: str | None = None
    salida_box_ms: int = 0
    parciales: tuple = ()


class BaseMonza(NamedTuple):
    inscritos: dict[str, dict]
    modelo: Modelo
    perdidas: tuple
    residuos: dict
    paradas: dict[str, dict[int, str]]
    transito_ms: int


@lru_cache(maxsize=1)
def base() -> BaseMonza:
    coches = cargar_vueltas()
    modelo = ajustar()
    perdidas = perdida_base(coches, modelo)
    fiab = perfiles_mecanicos(coches)
    pilotos = {}
    for p, filas in coches.items():
        f = filas[0]
        pilotos[p] = dict(
            piloto=p,
            dorsal=int(f["dorsal"]),
            cajon=int(f["cajon"]),
            equipo=f["equipo"],
            inicial=f["compuesto"],
            edad=int(f["edad_inicio"]),
            salida=parciales_reloj(f),
            riesgo=min(1.0, FACTOR_AVERIAS * fiab[p]["p_averia_estimada"]),
        )
    residuos = {
        (p, g): modelo.residuos_para(p, g)
        for p in coches
        for g in ("MEDIUM", "HARD", "SOFT")
    }
    # Servicio detenido desconocido en Monza. La mediana del carril excluye paradas sancionadas.
    carril = median(
        float(f["carril_oficial_s"])
        for fs in coches.values()
        for f in fs
        if f["entrada_pits"] == "1" and int(f["sancion_en_parada_s"]) == 0
    )
    # Calendario fijo de Monza. Si no hay parada observada por abandono,
    # se usa la primera vuelta de cambio mediana de quienes salieron con la misma goma.
    paradas = {
        p: {
            int(f["vuelta"]): siguiente["compuesto"]
            for f, siguiente in zip(filas, filas[1:])
            if f["entrada_pits"] == "1"
        }
        for p, filas in coches.items()
    }
    for p, plan in paradas.items():
        if not plan:
            goma = pilotos[p]["inicial"]
            vuelta = round(
                median(
                    min(v)
                    for q, v in paradas.items()
                    if v and pilotos[q]["inicial"] == goma
                )
            )
            plan[vuelta] = "MEDIUM" if goma == "HARD" else "HARD"
    return BaseMonza(
        pilotos, modelo, perdidas, residuos, paradas, round(carril * 1000) - 2500
    )


def correr(semilla: int):
    return disputar(Sorteos(semilla, base().inscritos))


def disputar(sorteos: Sorteos):
    """Procesa los sectores y conserva los sorteos para poder explicarlos."""
    inscritos, modelo, perdidas, residuos, paradas, transito = base()
    coef, margen, _ = calibrar()
    autos = {p: Auto(d["inicial"], d["edad"]) for p, d in inscritos.items()}
    caminos = {p: [] for p in autos}
    retiros = {}
    pendientes = set()
    pasos_sector = defaultdict(list)
    box = defaultdict(int)
    ocupacion = defaultdict(list)
    cola = [(0, d["cajon"], p) for p, d in inscritos.items()]
    heapq.heapify(cola)
    bandera = False
    while cola:
        ahora, cajon, p = heapq.heappop(cola)
        a = autos[p]
        d = inscritos[p]
        n, s = a.vuelta, a.sector
        # Los doblados terminan en su siguiente cruce de meta.
        if s == 1 and (bandera or n > VUELTAS):
            bandera = True
            continue
        if n > len(sorteos.ambiente):
            disponibles = [q for q in autos if q not in retiros and q not in pendientes]
            pendientes.update(sorteos.abrir_vuelta(n, ahora, disponibles))
        evento = sorteos.ambiente[-1]
        neutral = bool(evento["graves"])
        azar = sorteos.conduccion[p][n - 1]
        if s == 1:
            # El impacto excluye al coche antes de sortear una falla mecánica.
            if p in pendientes:
                retiros[p] = "accidente"
                continue
            if sorteos.averia(p, n, ahora):
                retiros[p] = "averia_mecanica"
                continue
            a.salida_box_ms = 0
            if a.siguiente:
                anterior = caminos[p][-1]
                servicio = round(2000 + 1600 * azar.servicio)
                equipo = d["equipo"]
                llegada = ahora + 2000
                espera = max(0, box[equipo] - llegada)
                box[equipo] = llegada + espera + servicio
                anterior.servicio_ms = servicio
                anterior.cola_ms = espera
                anterior.carril_ms = (
                    transito - (8000 if neutral else 0) + servicio + espera
                )
                a.salida_box_ms = anterior.carril_ms
                a.goma = a.siguiente
                a.edad = 0
            a.siguiente = paradas[p].get(n)
            if n == 1:
                a.parciales = d["salida"]
            else:
                resid = residuos[p, a.goma]
                muestra = resid[int(azar.residuo * len(resid))]
                tiempos = modelo.predecir(p, a.goma, a.edad, n) + muestra
                a.parciales = tuple(max(1000, round(t * 1000)) for t in tiempos)
        tiempo = a.parciales[s - 1] + round(
            1000 * (evento["leves"] * 1.2 + 12 * neutral) / 3
        )
        contexto = "salida" if n == 1 and s == 1 else "pista"
        if s == 1 and a.salida_box_ms:
            contexto = "salida_pits"
            tiempo += a.salida_box_ms + perdidas[1]
        if s == 3 and a.siguiente:
            contexto = "entrada_pits"
            tiempo += perdidas[0]
        fin = ahora + tiempo
        # Los rivales próximos ya entraron a este sector; sus salidas están programadas.
        if contexto == "pista":
            for entrada, q, fin_q, libre_q, ctx_q in reversed(pasos_sector[n, s]):
                gap = ahora - entrada
                if gap > 1000:
                    break
                if fin >= fin_q or ctx_q != "pista":
                    continue
                ventaja = (libre_q - tiempo) / 1000
                oportunidad = probabilidad(coef, s, gap / 1000, ventaja)
                pasa = not neutral and azar.duelos[s - 1] < oportunidad
                if not pasa:
                    fin = max(fin, fin_q + margen)
                    break
            # Encuentro físico entre coches en distinta vuelta. Se separa de los cambios de puesto.
            for entrada, vuelta_q, fin_q, ctx_q in reversed(ocupacion[s]):
                if ahora - entrada > 1500:
                    break
                if n != vuelta_q and fin < fin_q and ctx_q == "pista":
                    fin = (
                        max(fin + 120, fin_q + 120)
                        if neutral or n < vuelta_q
                        else fin + 120
                    )
        ocupacion[s].append((ahora, n, fin, contexto))
        pasos_sector[n, s].append((ahora, p, fin, tiempo, contexto))
        caminos[p].append(Paso(p, n, s, fin - ahora, fin, a.goma, a.edad, contexto))
        a.sector = s % 3 + 1
        if s == 3:
            a.vuelta += 1
            a.edad += 1
        heapq.heappush(cola, (fin, cajon, p))
    salida = clasificar(inscritos, caminos, retiros)
    return (
        salida
        | sorteos.informe()
        | {"impactos": sorteos.impactos, "causas": sorteos.causas}
    )


def mostrar_cruces():
    from .consola import ejemplo

    carrera, _ = ejemplo()
    print(f"7. Motor de eventos discretos | Semilla {carrera['semilla']}")
    print("Primera vuelta. Cada cruce queda ordenado por el reloj acumulado.")
    print("Reloj (s)     Piloto   Sector   Parcial (s)")
    for c in carrera["cruces"]:
        if c["vuelta"] == 1 and c["piloto"] in ("LEC", "NOR", "PER"):
            print(
                f"{c['reloj_ms']/1000:9.3f}     {c['piloto']}       S{c['sector']}      {c['parcial_ms']/1000:8.3f}"
            )
    print("El siguiente evento de cada coche se programa al terminar su sector.")


def mostrar_clasificacion():
    from .consola import ejemplo

    carrera, _ = ejemplo()
    print("Clasificación | Primero distancia recorrida, después tiempo")
    print("Puesto  Piloto   Vueltas   Reloj (s)   Estado")
    estados = {None: "Meta", "accidente": "Choque", "averia_mecanica": "Avería"}
    for p, f in sorted(
        carrera["resultado"].items(),
        key=lambda par: (-par[1]["vueltas"], par[1]["pista_ms"]),
    ):
        print(
            f"{f['puesto'] or 'NC':>5}   {p}      {f['vueltas']:5}    {f['pista_ms']/1000:9.3f}   {estados[f['causa_retiro']]}"
        )
    print("NC = sin clasificación. En un retiro se muestra el último cruce.")
    print(
        f"Salida para la web | {len(carrera['cruces'])} cruces para mover los coches en 3D."
    )


if __name__ == "__main__":
    mostrar_cruces()
    print()
    mostrar_clasificacion()
