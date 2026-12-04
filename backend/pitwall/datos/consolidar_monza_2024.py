# /// script
# dependencies = ["pymupdf==2.2"]
# ///
"""Regenera los CSV históricos (independientes de la calibración del simulador)."""
import csv
import json
import re
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

import pymupdf

from cobertura_monza_2024 import F1, OPEN, Tabla, descargar, indice

CARPETA = Path(__file__).parent
HISTORIA = "https://www.fia.com/sites/default/files/2024_16_ita_f1_r0_timing_racehistorychart_v01.pdf"
FINAL = "https://www.fia.com/sites/default/files/decision-document/2024%20Italian%20Grand%20Prix%20-%20Final%20Race%20Classification%20.pdf"
# Tiempo nominal observado en la parada de entrada. Informativo, nunca se suma.
EN_BOXES = {(27, 32): 10, (3, 11): 5}
# Diferencias documentadas entre el último paso por meta y el resultado publicado.
AJUSTE_META = {20: 10, 3: 15}


def pagina(url, numero):
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as respuesta:
        with pymupdf.open(stream=respuesta.read(), filetype="pdf") as doc:
            return doc[numero].get_text()


def segundos(reloj):
    total = Decimal(0)
    for parte in reloj.split(":"):
        total = total * 60 + Decimal(parte)
    return total


def tabla_f1(recurso):
    tabla = Tabla()
    tabla.feed(descargar(F1 + recurso))
    return tabla.filas


def guardar(nombre, filas):
    with (CARPETA / nombre).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, filas[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(filas)


def generar():
    texto = pagina(HISTORIA, 0).split("LAP 2\n")[0]
    primeras = {int(i): segundos(t) for i, t in re.findall(
        r"(?m)^(\d+)\n(?:[\d.]+\n)?(\d+:\d+\.\d{3})$", texto)}
    texto = pagina(FINAL, 1).split("OVERALL FASTEST LAP")[0]
    meta = {int(i): (int(n), segundos(t)) for i, n, t in re.findall(
        r"(?m)^(\d+)\n[^\n\d]+\n[^\n]+\n(\d+)\n((?:1:)?\d+:\d+\.\d{3})$", texto)}
    resultados = indice(tabla_f1("race-result"), lambda r: int(r[1]))
    parrilla = indice(tabla_f1("starting-grid"), lambda r: int(r[1]))
    carril = indice(tabla_f1("pit-stop-summary"), lambda r: (int(r[1]), int(r[4])))
    assert len(meta) == 20 and meta.keys() == primeras.keys() == resultados.keys() == parrilla.keys()

    def sesion(recurso):
        filas = json.loads(descargar(OPEN + recurso + "?session_key=9590"), parse_float=Decimal)
        assert all(r["session_key"] == 9590 for r in filas)
        return filas

    vueltas = indice(sesion("laps"), lambda r: (r["driver_number"], r["lap_number"]))
    pits = indice(sesion("pit"), lambda r: (r["driver_number"], r["lap_number"]))
    assert pits.keys() == carril.keys() and EN_BOXES.keys() <= pits.keys()
    neumaticos = {}
    for tanda in sesion("stints"):
        for n in range(tanda["lap_start"], tanda["lap_end"] + 1):
            clave = (tanda["driver_number"], n)
            assert clave not in neumaticos
            neumaticos[clave] = tanda

    filas, resumen = [], []
    for i, r in resultados.items():
        puesto, _, nombre, equipo, distancia, brecha, _ = r
        piloto = nombre.split()[-1]
        total, oficial = meta[i]
        assert total == int(distancia)
        numeros = sorted(n for dorsal, n in vueltas if dorsal == i)
        assert numeros == list(range(1, total + (2 if i == 22 else 1)))
        reloj = bruto = Decimal("0.000")
        ajuste = AJUSTE_META.get(i, 0)
        for n in numeros:
            clave = (i, n)
            v = vueltas[clave]
            tanda = neumaticos.get(clave)
            completa = n <= total
            raw = v["lap_duration"]
            assert completa == (raw is not None)
            assert completa == (tanda is not None)
            tiempo = primeras[i] if n == 1 else raw
            if completa:
                bruto += raw
                reloj += tiempo
            filas.append(dict(dorsal=i, piloto=piloto, equipo=equipo, cajon=parrilla[i][0],
                              vuelta=n, completada=int(completa), inicio_openf1_utc=v["date_start"],
                              tanda=tanda["stint_number"] if tanda else None,
                              compuesto=tanda["compound"] if tanda else None,
                              edad_inicio=tanda["tyre_age_at_start"] + n - tanda["lap_start"] if tanda else None,
                              s1=v["duration_sector_1"], s2=v["duration_sector_2"], s3=v["duration_sector_3"],
                              vuelta_openf1_s=raw, vuelta_reloj_s=tiempo, acumulado_pista_s=reloj if completa else None,
                              entrada_pits=int(clave in pits), salida_pits=int(v["is_pit_out_lap"]),
                              carril_oficial_s=carril[clave][6] if clave in carril else None,
                              servicio_detenido_s=pits[clave]["stop_duration"] if clave in pits else None,
                              sancion_en_parada_s=EN_BOXES.get(clave, 0),
                              ajuste_resultado_s=ajuste if n == total else 0))
        calculado = reloj + ajuste
        diferencia = calculado - oficial
        assert diferencia == 0, (piloto, diferencia)
        resumen.append(dict(dorsal=i, piloto=piloto, vueltas=total, puesto_oficial=puesto,
                            brecha_oficial=brecha, suma_openf1_s=bruto,
                            correccion_v1_fia_s=primeras[i]-vueltas[i, 1]["lap_duration"],
                            acumulado_pista_s=reloj, ajuste_resultado_s=ajuste,
                            resultado_calculado_s=calculado, tiempo_fia_s=oficial, residuo_s=diferencia))
    clasificados = [r for r in resumen if r["puesto_oficial"] != "NC"]
    orden = sorted(clasificados, key=lambda r: (-r["vueltas"], r["resultado_calculado_s"]))
    assert [int(r["puesto_oficial"]) for r in orden] == list(range(1, 20))
    assert len(filas) == len(vueltas) == 1009 and sum(r["completada"] for r in filas) == 1008
    guardar("monza_2024_vueltas.csv", filas)
    guardar("monza_2024_conciliacion.csv", resumen)


if __name__ == "__main__":
    generar()
