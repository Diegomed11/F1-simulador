"""Carrera contrafactual de Monza por eventos de cruce, con futuros emparejados."""

import heapq
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from math import erf, sqrt
from statistics import median

import numpy as np

from .parrilla import Paso, clasificar, parciales_reloj, perfiles_mecanicos, referencia
from .simulacion import (
    Compuesto,
    Configuracion,
    PENALIZACION_S,
    Pista,
    generar_escenario,
)
from .trafico import calibrar, probabilidad


@dataclass(frozen=True)
class Plan:
    paradas: tuple = ((15, "HARD"),)
    adaptar_lluvia: bool = True
    ordenes_por_coche: tuple = ()


@dataclass
class Auto:
    goma: str
    edad: int
    vuelta: int = 1
    sector: int = 1
    juego: int = 1
    siguiente: str | None = None
    salida_box_ms: int = 0
    parciales: tuple = ()
    compuestos: set = field(default_factory=set)


@lru_cache(maxsize=1)
def base():
    coches, _, modelo, perdidas, oficial, _ = referencia()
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
            riesgo=fiab[p]["p_averia_estimada"],
        )
    residuos = {
        (p, g): modelo.residuos_para(p, g)
        for p in coches
        for g in ("MEDIUM", "HARD", "SOFT")
    }
    real = {
        r["piloto"]: None if r["puesto_oficial"] == "NC" else int(r["puesto_oficial"])
        for r in oficial
    }
    # Servicio detenido desconocido en Monza. La mediana del carril excluye paradas sancionadas.
    carril = median(
        float(f["carril_oficial_s"])
        for fs in coches.values()
        for f in fs
        if f["entrada_pits"] == "1" and int(f["sancion_en_parada_s"]) == 0
    )
    return (
        coches,
        pilotos,
        modelo,
        perdidas,
        residuos,
        real,
        round(carril * 1000) - 2500,
    )


@lru_cache(maxsize=100000)
def ritmo(p, g, edad, n):
    return tuple(base()[2].predecir(p, "MEDIUM" if g == "INTERMEDIATE" else g, edad, n))


def extra_superficie(g, pista):
    return PENALIZACION_S[
        Compuesto.INTERMEDIO if g == "INTERMEDIATE" else Compuesto.SECO
    ][pista]


def reservar_box(libre, llegada, servicio):
    espera = max(0, libre - llegada)
    return espera, llegada + espera + servicio


def coste_puestos(tiempo, rivales, dispersion):
    """Número esperado de rivales por delante bajo errores normales de proyección."""
    return sum((1 + erf((tiempo - r) / (sqrt(2) * dispersion))) / 2 for r in rivales)


def rivales(piloto, ambito):
    inscritos = base()[1]
    if piloto not in inscritos:
        raise ValueError("Piloto desconocido.")
    if ambito == "automatico":
        return []
    return [
        p
        for p in inscritos
        if p == piloto
        or (
            ambito == "equipo" and inscritos[p]["equipo"] == inscritos[piloto]["equipo"]
        )
    ]


def preparar_azar(semilla, clima, tasa):
    config = Configuracion(vueltas=53, tasa_incidentes=tasa)
    inicio = Pista.HUMEDA if clima == "variable" else Pista.SECA
    escenario = generar_escenario(
        config, inicio, 53, semilla, pista_fija=clima not in ("variable", "cambiante")
    )
    condiciones = [inicio] + [x.pista_siguiente for x in escenario.vueltas[:-1]]
    inscritos = base()[1]
    sorteos = {}
    for p, d in inscritos.items():
        # Columnas fijas por vuelta para mecánica, residuos, duelos y servicio.
        rng = np.random.default_rng([semilla, d["dorsal"], 9590])
        sorteos[p] = rng.random((53, 7))
    rng = np.random.default_rng([semilla, 9590])
    afectados = [rng.random(x.graves) for x in escenario.vueltas]
    return escenario.vueltas, condiciones, sorteos, afectados


@lru_cache(maxsize=90000)
def coste_tanda(p, g, edad, n, horizonte):
    # El modelo 4B es lineal en edad y vuelta para cada piloto y compuesto.
    fin = n + horizonte - 1
    return (
        horizonte
        * (sum(ritmo(p, g, edad, n)) + sum(ritmo(p, g, edad + horizonte - 1, fin)))
        / 2
    )


def proyectar(p, n, goma, edad, superficie, paradas, coste_normal):
    """Suma las tandas previstas desde V(n+1) hasta la bandera."""
    inicio = n + 1
    total = 0.0
    for vuelta, nueva in (*paradas, (53, None)):
        if vuelta < inicio:
            continue
        longitud = vuelta - inicio + 1
        total += coste_tanda(
            p, goma, edad, inicio, longitud
        ) + longitud * extra_superficie(goma, superficie)
        if nueva is not None:
            total += coste_normal
            goma, edad = nueva, 0
        inicio = vuelta + 1
    return total


def decidir(p, a, superficie, neutral, cola, trafico, plan, controlado, alternar):
    n = a.vuelta
    if n == 53:
        return None, None, 0.0, 0.0, "Última vuelta"
    seco = "MEDIUM" if a.goma == "HARD" and alternar else "HARD"
    propuesta = seco if superficie == Pista.SECA else "INTERMEDIATE"
    calendario = dict(plan.paradas) if controlado else {}
    calendario.update(
        {v: g for coche, v, g in plan.ordenes_por_coche if controlado and coche == p}
    )
    orden = calendario.get(n)
    propuesta = orden or propuesta
    obligatoria = (
        n == 52 and alternar and superficie == Pista.SECA and propuesta == a.goma
    )
    if obligatoria:
        propuesta = seco
    normal = (base()[6] + 2500 + sum(base()[3])) / 1000
    coste_box = normal - (8 if neutral else 0) + cola + trafico
    programadas = tuple(sorted((v, g) for v, g in calendario.items() if v > n))
    siguientes = programadas
    if not controlado and alternar and superficie == Pista.SECA:
        siguientes = ((max(n + 1, ventanas()[p]), seco),) if n < 52 else ()
    seguir = proyectar(p, n, a.goma, a.edad + 1, superficie, siguientes, normal)
    parar = coste_box + proyectar(p, n, propuesta, 0, superficie, programadas, normal)
    motivo = "Continuar"
    if obligatoria or (n == 52 and alternar and superficie == Pista.SECA and not orden):
        motivo = "Segundo compuesto de seco"
    elif orden:
        motivo = "Orden del muro"
    elif (
        (propuesta == "INTERMEDIATE") != (a.goma == "INTERMEDIATE")
        and a.edad >= 1
        and parar < seguir
        and (not controlado or plan.adaptar_lluvia)
    ):
        motivo = "Cambio de superficie"
    elif not controlado and a.edad >= 3 and parar < seguir:
        motivo = "Coste proyectado hasta meta"
    return (
        propuesta if motivo != "Continuar" else None,
        propuesta,
        seguir,
        parar,
        motivo,
    )


@lru_cache(maxsize=1)
def ventanas():
    return {
        p: next((int(f["vuelta"]) for f in filas if f["entrada_pits"] == "1"), 20)
        for p, filas in base()[0].items()
    }


def ajustar_fiabilidad(coche, factor):
    return dict(coche, riesgo=min(1.0, coche["riesgo"] * factor))


def correr(
    piloto="LEC",
    ambito="piloto",
    plan=Plan(),
    semilla=42,
    clima="seco",
    tasa=0.08,
    detalle=True,
    azar=None,
    corte_ms=0,
    plan_previo=None,
    futuro=None,
    calendario_real=False,
    ordenes_directo=(),
    factor_averias=1,
):
    coches, inscritos, _, perdidas, residuos, real, transito = base()
    if factor_averias != 1:
        # Mantener intacta la calibración compartida por los estudios históricos.
        inscritos = {p: ajustar_fiabilidad(d, factor_averias) for p, d in inscritos.items()}
    controlados = set(rivales(piloto, ambito))
    if calendario_real:
        clima, tasa = "seco", 0
    eventos, condiciones, sorteos, afectados = azar or preparar_azar(
        semilla, clima, tasa
    )
    coef, margen, _ = calibrar()
    autos = {p: Auto(d["inicial"], d["edad"]) for p, d in inscritos.items()}
    caminos = {p: [] for p in autos}
    retiros = {}
    pendientes = set()
    registro = []
    duelos = []
    pasos_sector = defaultdict(list)
    box = defaultdict(int)
    ultimo_paso_meta = {}
    llegadas_box = {}
    pronosticos = {
        p: sum(d["salida"]) / 1000 + coste_tanda(p, d["inicial"], d["edad"] + 1, 2, 52)
        for p, d in inscritos.items()
    }
    ocupacion = defaultdict(list)
    cola = [(0, d["cajon"], p) for p, d in inscritos.items()]
    heapq.heapify(cola)
    incidentes_graves = []
    ordenes_en_pista = {}
    for codigo, vuelta, instante, compuesto in ordenes_directo:
        ordenes_en_pista.setdefault((codigo, vuelta), []).append((instante, compuesto))
    vuelta_lider = 0
    bandera = None
    while cola:
        ahora, cajon, p = heapq.heappop(cola)
        a = autos[p]
        d = inscritos[p]
        if futuro is not None and ahora > corte_ms:
            eventos_n, _, sorteos, afectados_n = preparar_azar(futuro, clima, tasa)
            eventos = eventos[:vuelta_lider] + eventos_n[vuelta_lider:]
            afectados = afectados[:vuelta_lider] + afectados_n[vuelta_lider:]
            if clima in ("variable", "cambiante") and vuelta_lider < 53:
                desde = condiciones[max(0, vuelta_lider - 1)]
                transiciones = generar_escenario(
                    Configuracion(tasa_incidentes=tasa),
                    desde,
                    53 - vuelta_lider,
                    futuro,
                )
                condiciones = condiciones[:vuelta_lider] + [
                    x.pista_siguiente for x in transiciones.vueltas
                ]
            futuro = None
        # El evento se procesa al cruzar la línea, antes de proyectar el sector siguiente.
        if caminos[p] and caminos[p][-1].sector == 3:
            ultimo_paso_meta[p] = (caminos[p][-1].vuelta, ahora)
            if caminos[p][-1].vuelta == 53 and bandera is None:
                bandera = ahora
            if bandera is not None and ahora >= bandera:
                continue
        n, s = a.vuelta, a.sector
        if n > vuelta_lider:
            vuelta_lider = n
            disponibles = sorted(
                codigo
                for codigo in autos
                if codigo not in retiros and codigo not in pendientes
            )
            for sorteo in afectados[n - 1]:
                if not disponibles:
                    break
                afectado = disponibles.pop(int(sorteo * len(disponibles)))
                pendientes.add(afectado)
                if detalle:
                    incidentes_graves.append(
                        dict(vuelta_lider=n, reloj_ms=ahora, piloto=afectado)
                    )
        ambiente = condiciones[vuelta_lider - 1]
        evento = eventos[vuelta_lider - 1]
        neutral = bool(evento.graves)
        azar_v = sorteos[p][n - 1]
        eq = d["equipo"]
        if s == 1:
            if calendario_real and p == "TSU" and n == 8:
                retiros[p] = "abandono_historico"
                continue
            if not calendario_real and (p in pendientes or azar_v[0] < d["riesgo"]):
                retiros[p] = "accidente" if p in pendientes else "averia_mecanica"
                continue
            if a.siguiente:
                anterior = caminos[p][-1]
                servicio = round(2000 + 1600 * azar_v[6])
                espera, box[eq] = reservar_box(box[eq], ahora + 2000, servicio)
                anterior.servicio_ms = servicio
                anterior.cola_ms = espera
                anterior.carril_ms = (
                    transito - (8000 if neutral else 0) + servicio + espera
                )
                if calendario_real:
                    fila = coches[p][n - 2]
                    anterior.carril_ms = round(1000 * float(fila["carril_oficial_s"]))
                    anterior.sancion_en_parada_ms = 1000 * int(
                        fila["sancion_en_parada_s"]
                    )
                    anterior.servicio_ms = None
                    anterior.cola_ms = 0
                a.salida_box_ms = anterior.carril_ms
                a.goma = a.siguiente
                a.edad = 0
                if calendario_real:
                    a.edad = int(coches[p][n - 1]["edad_inicio"])
                a.juego += 1
            else:
                a.salida_box_ms = 0
            a.compuestos.add(a.goma)
            delante = pasos_sector[n, 1][-1] if pasos_sector[n, 1] else None
            gap = (ahora - delante[0]) / 1000 if delante else None
            proyeccion = ahora + sum(ritmo(p, a.goma, a.edad, n)) * 1000
            espera_prevista = max(0.0, (box[eq] - proyeccion) / 1000)
            conflicto = llegadas_box.get(eq)
            retraso_companero = 0.0
            if conflicto and conflicto[0] != p and conflicto[0] not in retiros:
                diferencia = (proyeccion - conflicto[1]) / 1000
                if 0 <= diferencia < 2.5:
                    espera_prevista = max(espera_prevista, 2.5 - diferencia)
                if -2.5 < diferencia < 0:
                    retraso_companero = 2.5 + diferencia
            # Proyectar la reincorporación con el último cruce de meta conocido.
            coste_estimado = (transito + 2500) / 1000 - (8 if neutral else 0)
            trafico = 0.0
            for q, (v_meta, t_meta) in ultimo_paso_meta.items():
                if q == p or q in retiros or v_meta not in (n - 1, n - 2):
                    continue
                estimado = t_meta
                if v_meta == n - 2:
                    b = autos[q]
                    estimado += 1000 * sum(ritmo(q, b.goma, b.edad, n))
                if 0 < (ahora - estimado) / 1000 + coste_estimado < 1.5:
                    trafico += 0.35
            politica = plan_previo if ahora < corte_ms and plan_previo else plan
            montar, alternativa, seguir, parar, motivo = decidir(
                p,
                a,
                ambiente,
                neutral,
                espera_prevista,
                trafico,
                politica,
                p in controlados,
                len(a.compuestos) == 1 and a.goma != "INTERMEDIATE",
            )
            if (
                montar
                and p not in controlados
                and retraso_companero
                and motivo in ("Coste proyectado hasta meta", "Cambio de superficie")
            ):
                otros = [
                    t
                    for q, t in pronosticos.items()
                    if inscritos[q]["equipo"] != eq and q not in retiros
                ]
                # Error de extrapolación aproximado, con dispersión creciente hacia meta.
                sigma = max(0.35, 0.5 * sqrt(53 - n))
                t_actual = proyeccion / 1000
                t_otro = pronosticos[conflicto[0]]
                equipo_sigue = coste_puestos(
                    t_actual + seguir, otros, sigma
                ) + coste_puestos(t_otro, otros, sigma)
                equipo_para = coste_puestos(
                    t_actual + parar, otros, sigma
                ) + coste_puestos(t_otro + retraso_companero, otros, sigma)
                if equipo_para > equipo_sigue:
                    montar = None
                    motivo = "Proteger el puesto del compañero"
            # Las previsiones de los rivales sólo usan el reloj y el juego ya observados.
            pronosticos[p] = proyeccion / 1000 + (
                coste_tanda(p, a.goma, a.edad + 1, n + 1, 53 - n) if n < 53 else 0
            )
            if calendario_real:
                montar = (
                    coches[p][n]["compuesto"]
                    if n < len(coches[p]) and coches[p][n - 1]["entrada_pits"] == "1"
                    else None
                )
                motivo = "Estrategia histórica"
            if montar:
                llegadas_box[eq] = (p, proyeccion)
            if detalle:
                registro.append(
                    dict(
                        piloto=p,
                        equipo=eq,
                        vuelta=n,
                        reloj_ms=ahora,
                        superficie=ambiente.value,
                        juego=a.juego,
                        compuesto=a.goma,
                        edad=a.edad,
                        riesgo_por_vuelta=d["riesgo"],
                        puesto_en_linea=len(pasos_sector[n, 1]) + 1,
                        delante=delante[1] if delante else None,
                        gap_s=None if gap is None else round(gap, 3),
                        neutralizada=neutral,
                        seguir_s=round(seguir, 3),
                        parar_s=round(parar, 3),
                        horizonte=53 - n,
                        alternativa=alternativa,
                        montar=montar,
                        motivo=motivo,
                        cola_prevista_s=round(espera_prevista, 3),
                        retraso_companero_s=round(retraso_companero, 3),
                        trafico_previsto_s=trafico,
                    )
                )
            a.siguiente = montar
            g = "MEDIUM" if a.goma == "INTERMEDIATE" else a.goma
            resid = residuos[p, g]
            muestra = resid[int(azar_v[1] * len(resid))]
            a.parciales = tuple(
                max(1000, round((x + y) * 1000))
                for x, y in zip(ritmo(p, g, a.edad, n), muestra)
            )
            if n == 1:
                a.parciales = d["salida"]
        if s == 3 and (p, n) in ordenes_en_pista:
            for instante, goma in ordenes_en_pista[p, n]:
                if instante <= ahora:
                    if (
                        n == 52
                        and len(a.compuestos) == 1
                        and a.goma != "INTERMEDIATE"
                        and ambiente == Pista.SECA
                        and goma in (None, a.goma)
                    ):
                        a.siguiente = "MEDIUM" if a.goma == "HARD" else "HARD"
                    else:
                        a.siguiente = goma
        tiempo = a.parciales[s - 1] + round(
            1000
            * (extra_superficie(a.goma, ambiente) + evento.leves * 1.2 + 12 * neutral)
            / 3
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
                pasa = not neutral and azar_v[1 + s] < oportunidad
                if detalle:
                    duelos.append(
                        dict(
                            piloto=p,
                            rival=q,
                            vuelta=n,
                            sector=s,
                            gap_ms=gap,
                            probabilidad=round(oportunidad, 5),
                            pasa=bool(pasa),
                            neutralizada=neutral,
                            reloj_inicio_ms=ahora,
                        )
                    )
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
    ajustes = referencia()[1] if calendario_real else dict.fromkeys(coches, 0)
    salida = clasificar(coches, caminos, retiros, ajustes, detalle)
    # Art. 62. Se ordena por distancia y luego por cruce. Retirarse y clasificar son independientes.
    resultados = salida["resultado"]
    orden = sorted(
        autos,
        key=lambda p: (
            -resultados[p]["vueltas"],
            resultados[p]["total_ms"],
            inscritos[p]["cajon"],
        ),
    )
    for i, p in enumerate(orden, 1):
        r = resultados[p]
        r["puesto"] = i if bandera is not None and r["vueltas"] >= 47 else None
        r["puesto_real"] = real[p]
    if detalle:
        salida.update(
            inscritos=list(inscritos.values()),
            decisiones=registro,
            duelos=duelos,
            ambiente=[
                dict(vuelta=i + 1, superficie=s.value, leves=e.leves, graves=e.graves)
                for i, (s, e) in enumerate(zip(condiciones, eventos))
            ],
            seleccion=sorted(controlados),
            incidentes_graves=incidentes_graves,
            semilla=semilla,
        )
    return salida


def comparar_politicas(
    piloto, ambito, a, b, semilla, clima, tasa, repeticiones, desde=1
):
    seleccion = rivales(piloto, ambito)
    real = base()[5]
    corte = 0
    if desde > 1:
        referencia_a = correr(piloto, ambito, a, semilla, clima, tasa)
        decision = next(
            (
                d
                for d in referencia_a["decisiones"]
                if d["piloto"] == piloto and d["vuelta"] == desde
            ),
            None,
        )
        if not decision:
            raise ValueError("El piloto ya terminó antes de esa vuelta de decisión.")
        corte = decision["reloj_ms"]
    cuentas = {letra: Counter() for letra in "AB"}
    distribuciones = {letra: {p: Counter() for p in seleccion} for letra in "AB"}
    pares = Counter()
    detalle_pares = []
    base_real = sum(real[p] or 21 for p in seleccion)
    semillas = np.random.SeedSequence(semilla).generate_state(repeticiones)
    for s in semillas:
        seed = int(s)
        resultados = []
        muestras = preparar_azar(semilla if desde > 1 else seed, clima, tasa)
        for letra, politica in (("A", a), ("B", b)):
            if letra == "B" and a == b:
                r = resultados[0]
            else:
                r = correr(
                    piloto,
                    ambito,
                    politica,
                    semilla if desde > 1 else seed,
                    clima,
                    tasa,
                    False,
                    muestras,
                    corte,
                    a,
                    seed if desde > 1 else None,
                )["resultado"]
            resultados.append(r)
            puestos = [r[p]["puesto"] or 21 for p in seleccion]
            cuentas[letra].update(
                victoria=int(1 in puestos),
                mejora=int(sum(puestos) < base_real),
                suma_puestos=sum(puestos),
            )
            for p in seleccion:
                distribuciones[letra][p][r[p]["puesto"] or "NC"] += 1
        sa, sb = [sum(r[p]["puesto"] or 21 for p in seleccion) for r in resultados]
        pares["A" if sa < sb else "B" if sb < sa else "empate"] += 1
        detalle_pares.append(dict(semilla_futura=seed, puestos_a=sa, puestos_b=sb))
    return dict(
        repeticiones=repeticiones,
        corte_ms=corte,
        desde=desde,
        seleccion=seleccion,
        pares=dict(pares),
        politicas={
            l: dict(
                p_ganar=c["victoria"] / repeticiones,
                p_mejorar=c["mejora"] / repeticiones,
                puestos_medios=c["suma_puestos"] / repeticiones,
                distribucion={
                    p: {str(k): v for k, v in xs.items()}
                    for p, xs in distribuciones[l].items()
                },
            )
            for l, c in cuentas.items()
        },
        muestras=detalle_pares,
    )
