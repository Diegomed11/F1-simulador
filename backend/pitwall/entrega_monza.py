"""Reproduce las dos demostraciones y su informe desde los datos del clon."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from .api_monza import Corrida, Experimento, estrategias, gran_premio
from .explicacion import explicar
from .competicion import correr
from .parrilla import cargar, referencia
from .trafico import calibrar

DESTINO = Path(__file__).resolve().parents[2] / "ejemplos" / "entrega_monza"


def generar(destino):
    destino.mkdir(parents=True, exist_ok=True)
    informe = [
        "# Monza 2024 · Comparación de estrategias",
        "",
        "Se dirige a Carlos Sainz, cuarto en la carrera oficial. El plan A programa duros al final de V15. "
        "El B programa duros en V16 y V38. Ambos pueden responder a la lluvia. Cada par comparte los sorteos "
        "de sus 20 coches. NC vale 21 al puntuar la estrategia. Los puestos de la carrera real proceden de la conciliación 4A.",
        "",
        "| Superficie inicial | Plan | Victorias | Mejora frente a P4 | Puesto medio |",
        "|---|---|---:|---:|---:|",
    ]
    diferencias = []
    for clima in ("seco", "variable"):
        q = Experimento(piloto="SAI", clima=clima, semilla=2024, repeticiones=64)
        mc = estrategias(q)
        corrida = gran_premio(Corrida(**q.model_dump(exclude={"repeticiones"})))
        decision = next(
            d
            for d in corrida["decisiones"]
            if d["piloto"] == "SAI" and d["vuelta"] == 15
        )
        evidencia = explicar(decision)
        (destino / f"decision_{clima}.ttl").write_text(
            evidencia["turtle"], encoding="utf-8"
        )
        contenido = dict(
            parametros=q.model_dump(),
            resultado_plan_a=corrida["resultado"],
            montecarlo=mc,
        )
        (destino / f"{clima}.json").write_text(
            json.dumps(contenido, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        for l, pol in mc["politicas"].items():
            informe.append(
                f"| {clima} | {l} | {pol['p_ganar']:.1%} | {pol['p_mejorar']:.1%} | {pol['puestos_medios']:.2f} |"
            )
        delta = np.array([r["puestos_a"] - r["puestos_b"] for r in mc["muestras"]])
        margen = 1.96 * delta.std(ddof=1) / len(delta) ** 0.5
        diferencias.append(
            f"- {clima.capitalize()}. A ganó {mc['pares'].get('A', 0)} pares, B ganó {mc['pares'].get('B', 0)} "
            f"y hubo {mc['pares'].get('empate', 0)} empates. Diferencia media A − B de {delta.mean():.2f} puestos "
            f"(intervalo Monte Carlo aproximado del 95 % de {delta.mean() - margen:.2f} a {delta.mean() + margen:.2f})."
        )
    resumen = defaultdict(lambda: [0, 0.0, 0])
    for r in cargar("fiabilidad_2024/validacion_r16_24.csv"):
        a = resumen[r["gp"]]
        a[0] += int(r["averia"])
        a[1] += float(r["averias_esperadas"] or 0)
        a[2] += int(not r["exposicion"])
    _, _, t = calibrar()
    control = correr(semilla=2024, calendario_real=True)
    observado = referencia()[-1]
    brechas = []
    comparacion = []
    for p, r in control["resultado"].items():
        o = observado["resultado"][p]
        if (
            r["brecha_ms"] is not None
            and o["brecha_ms"] is not None
            and r["vueltas"] == o["vueltas"]
        ):
            brechas.append(abs(r["brecha_ms"] - o["brecha_ms"]) / 1000)
        comparacion.append(
            dict(
                piloto=p,
                oficial=o["puesto"],
                simulado=r["puesto"],
                vueltas_reales=o["vueltas"],
                vueltas_simuladas=r["vueltas"],
                brecha_real_ms=o["brecha_ms"],
                brecha_simulada_ms=r["brecha_ms"],
            )
        )
    cambios = [
        Counter(x["contexto"] for x in c["cambios"] if x["vuelta"] >= 40)
        for c in (observado, control)
    ]
    with (destino / "control_trafico.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=comparacion[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(comparacion)
    with (DESTINO.parent / "ritmo_monza_2024/errores.csv").open(encoding="utf-8") as f:
        errores = next(r for r in csv.DictReader(f) if r["grupo"] == "total")
    informe += [
        "",
        "## Resultados emparejados",
        "",
        "64 futuros por escenario, desde la salida. "
        "Los intervalos expresan el error de muestreo con parámetros fijos.",
        "",
        *diferencias,
        "",
        "## Errores y validación",
        "",
        f"En tandas completas reservadas, el error absoluto medio de ritmo fue de {errores['mae_s1']}, "
        f"{errores['mae_s2']} y {errores['mae_s3']} s por sector, y {errores['mae_vuelta']} s por vuelta. "
        f"La referencia por compuesto obtuvo {errores['mae_base_vuelta']} s por vuelta.",
        "",
        f"Tráfico. En V2–39 hubo {t['alcances_ajuste']} alcances próximos previstos en la muestra de ajuste. "
        f"En V40–53 se reservaron {t['alcances_reserva']} y se observaron {t['inversiones_reserva']} inversiones, "
        f"frente a {t['esperadas_reserva']:.2f} esperadas. Brier {t['brier']}. La muestra es pequeña y el modelo sobreestima los pases en reserva.",
        "",
        f"Tras un alcance sin inversión, la mediana de brecha en reserva fue {t['margen_reserva_ms']} ms. El margen "
        f"de seguimiento del ajuste es {t['margen_ms']} ms. Con el calendario real de paradas, las sanciones de 4A, el retiro "
        f"histórico y semilla 2024, la corrida de control da un error absoluto medio de brecha de {np.mean(brechas):.3f} s "
        f"entre los {len(brechas)} coches con brechas y distancias comparables. En V40–53 se observaron {cambios[0]['pista']} "
        f"inversiones en pista y {cambios[0]['pits']} en sectores de pits. El control produjo {cambios[1]['pista']} y "
        f"{cambios[1]['pits']}, respectivamente. El CSV adjunto conserva los 20 puestos y distancias.",
        "",
        "Fiabilidad. Se mantuvieron fijas las estimaciones de las rondas 1–15. El número esperado usa la exposición observada "
        "de cada inscripción posterior multiplicada por su tasa previa. Los DNS aportan cero. Se omite la exposición desconocida "
        "en los DSQ sin vueltas publicadas. F1DB codifica el retiro de Tsunoda en Italia como sobrecalentamiento.",
        "",
        "| GP reservado | Averías observadas | Esperadas | Exposiciones ausentes |",
        "|---|---:|---:|---:|",
    ]
    for gp, (obs, esp, falta) in resumen.items():
        informe.append(f"| {gp} | {obs} | {esp:.3f} | {falta} |")
    informe += [
        f"| Total | {sum(v[0] for v in resumen.values())} | {sum(v[1] for v in resumen.values()):.3f} | {sum(v[2] for v in resumen.values())} |",
        "",
        "Los sectores de Monza se calibraron en seco. El efecto del agua, la frecuencia y gravedad de incidentes, "
        "los tiempos de servicio, los recargos de tráfico y el horizonte de estrategia son supuestos de escenario. "
        "Las tasas proceden de nueve averías previas y subestiman el total posterior. Las frecuencias de victoria y mejora "
        "son resultados del simulador con estas hipótesis.",
        "",
        "Desde la raíz, ejecutar `python -m backend.pitwall.entrega_monza`. Los JSON contienen los parámetros, los resultados "
        "por piloto y las semillas futuras. Los archivos Turtle guardan la información disponible en V15 del plan A.",
        "",
        "[Resultados oficiales de Monza](https://www.formula1.com/en/results/2024/races/1244/italy/race-result) · "
        "[F1DB, revisión de los datos](https://github.com/f1db/f1db/tree/39e0fdecb216a5104e3ebaa58ad51acb57509784/src/data/seasons/2024/races)",
    ]
    (destino / "informe.md").write_text("\n".join(informe) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destino", type=Path, default=DESTINO)
    generar(parser.parse_args().destino)
