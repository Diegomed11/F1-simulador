"""Genera la cobertura por dorsal de Monza 2024 desde OpenF1 y Formula 1."""
import json
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from time import sleep
from urllib.request import urlopen

OPEN = "https://api.openf1.org/v1/"
F1 = "https://www.formula1.com/en/results/2024/races/1244/italy/"
DESTINO = Path(__file__).with_name("cobertura_monza_2024.md")


class Tabla(HTMLParser):
    """Extrae las filas de datos de la tabla de resultados de F1."""
    def __init__(self):
        super().__init__()
        self.filas = []
        self.fila = []
        self.texto = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.fila = []
        if tag == "td":
            self.texto = []

    def handle_data(self, data):
        if self.texto is not None:
            self.texto.append(data)

    def handle_endtag(self, tag):
        if tag == "td" and self.texto is not None:
            self.fila.append(" ".join(" ".join(self.texto).split()))
            self.texto = None
        if tag == "tr" and self.fila:
            self.filas.append(self.fila)


def descargar(url):
    with urlopen(url, timeout=60) as respuesta:
        return respuesta.read().decode("utf-8")


def indice(filas, clave):
    res = {clave(f): f for f in filas}
    if len(res) != len(filas):
        raise ValueError("Clave repetida en la fuente")
    return res


def generar():
    fuentes = {}
    datos = {}
    for k in ("drivers", "laps", "stints", "pit", "session_result", "race_control", "starting_grid"):
        sesion = 9586 if k == "starting_grid" else 9590
        fuentes[k] = f"{OPEN}{k}?session_key={sesion}"
        datos[k] = json.loads(descargar(fuentes[k]))
        if not datos[k] or any(r["session_key"] != sesion for r in datos[k]):
            raise ValueError(f"Respuesta de sesión inesperada en {k}")
        sleep(.4)
    for k in ("starting-grid", "race-result", "pit-stop-summary"):
        fuentes[k] = F1 + k
        tabla = Tabla()
        tabla.feed(descargar(fuentes[k]))
        datos[k] = tabla.filas

    dorsal = lambda r: r["driver_number"]
    pilotos = indice(datos["drivers"], dorsal)
    parrilla = indice(datos["starting_grid"], dorsal)
    resultados = indice(datos["session_result"], dorsal)
    oficial = indice(datos["race-result"], lambda r: int(r[1]))
    salida = indice(datos["starting-grid"], lambda r: int(r[1]))
    if len(oficial) != 20 or not all(d.keys() == oficial.keys() for d in (salida, pilotos, parrilla, resultados)):
        raise ValueError("Revisar inscritos: las listas de dorsales difieren")
    lineas = [
        "# Cobertura de Monza 2024 · sesión 9590", "",
        "Cruce por dorsal. Salida, meta, distancia y vueltas proceden de Formula 1. Se contrastan con "
        "OpenF1, que publica la parrilla en la sesión de clasificación 9586 del mismo evento (1244). "
        "Los denominadores corresponden a las vueltas acreditadas a cada piloto.", "",
        "| Dorsal · piloto | Equipo oficial | Salida → meta | Tiempo o diferencia oficial | Vueltas con tiempo / oficiales | S1 / S2 / S3 disponibles | Tandas (compuesto y vueltas) | Entrada a pits (vuelta) | Faltantes o diferencias individuales |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    compuesto = {"MEDIUM": "M", "HARD": "H", "SOFT": "S"}
    for i, f in oficial.items():
        puesto, _, nombre, equipo, vueltas, brecha, _ = f
        n = int(vueltas)
        r = resultados[i]
        obs = []
        if int(salida[i][0]) != parrilla[i]["position"]:
            obs.append(f"Cajón OpenF1 {parrilla[i]['position']}")
        esperado = None if puesto == "NC" else int(puesto)
        if (r["position"], r["number_of_laps"], r["dnf"]) != (esperado, n, brecha == "DNF"):
            obs.append(f"Resultado OpenF1 {r['position']}, {r['number_of_laps']} vueltas, DNF={r['dnf']}")
        if puesto == "1":
            h, m, sec = brecha.split(":")
            coincide = abs(r["duration"] - (3600*int(h) + 60*int(m) + float(sec))) < .0005
        elif brecha.endswith("s"):
            coincide = float(brecha[1:-1]) == r["gap_to_leader"]
        elif brecha == "DNF":
            coincide = r["dnf"]
        else:
            coincide = brecha.upper() == r["gap_to_leader"]
        if not coincide:
            obs.append("Revisar brecha de OpenF1")
        laps = indice([l for l in datos["laps"] if dorsal(l) == i], lambda l: l["lap_number"])
        oficiales = range(1, n+1)
        conteos = []
        for campo, etiqueta in [("lap_duration","Tiempo"), ("duration_sector_1","S1"),
                                ("duration_sector_2","S2"), ("duration_sector_3","S3"), ("date_start","Inicio")]:
            faltan = [v for v in oficiales if laps.get(v, {}).get(campo) is None]
            conteos.append(n-len(faltan))
            if faltan:
                obs.append(f"{etiqueta} ausente V" + ", ".join(map(str, faltan)))
        for extra in sorted(laps.keys() - set(oficiales)):
            obs.append(f"V{extra} fuera de distancia oficial" + (" sin tiempo" if laps[extra]["lap_duration"] is None else ""))
        tandas = sorted((t for t in datos["stints"] if dorsal(t) == i), key=lambda t:t["lap_start"])
        cubiertas = Counter(v for t in tandas if t["compound"] in compuesto and t["tyre_age_at_start"] is not None
                            for v in range(t["lap_start"],t["lap_end"]+1))
        if cubiertas != Counter(oficiales):
            obs.append("Revisar cobertura de compuesto/edad")
        pits = sorted(x["lap_number"] for x in datos["pit"] if dorsal(x) == i)
        pits_f1 = sorted(int(x[4]) for x in datos["pit-stop-summary"] if int(x[1]) == i)
        if pits != pits_f1:
            obs.append(f"Entradas oficiales {pits_f1}")
        if any(x["lane_duration"] is None for x in datos["pit"] if dorsal(x) == i):
            obs.append("Falta duración en carril")
        desglose = " · ".join(f"{compuesto[t['compound']]} {t['lap_start']}–{t['lap_end']}" for t in tandas)
        c = " / ".join(map(str,conteos[1:4]))
        paradas = ", ".join(map(str,pits)) or "0 paradas"
        lineas.append(f"| {i} · {nombre} | {equipo} | {salida[i][0]} → {puesto} | {brecha} | {conteos[0]}/{n} | {c} | {desglose} | {paradas} | {'; '.join(obs) or '—'} |")
    sin_servicio = sum(x["stop_duration"] is None for x in datos["pit"])
    lineas.extend(["", "M = medio, H = duro, S = blando. NC = sin clasificación. El guion indica que los campos evaluados coinciden o están presentes. Los doblados completaron su distancia oficial.",
        "", f"**Limitación común de pits.** Hay {len(datos['pit'])} entradas. En {sin_servicio} falta el tiempo detenido (`stop_duration`). La duración en carril incluye tránsito y servicio. "
        "OpenF1 informa el inicio de vuelta y su duración. El instante de cruce derivado de ambos es una estimación.",
        "", "**Penalizaciones registradas por dirección de carrera**", ""])
    for evento in datos["race_control"]:
        mensaje = evento["message"]
        if "SECOND TIME PENALTY FOR CAR" in mensaje:
            lineas.append("- " + mensaje.split(" - ")[0].removeprefix("FIA STEWARDS: "))
    lineas.extend(["", "La clasificación oficial ya incorpora las sanciones. El [informe de conciliación](monza_2024_conciliacion.csv) detalla el ajuste entre el reloj en pista y el resultado publicado.",
                   "", "**Fuentes consultadas**", ""])
    lineas.extend(f"- [{k}]({url})" for k,url in fuentes.items())
    DESTINO.write_text("\n".join(lineas)+"\n",encoding="utf-8")


if __name__ == "__main__":
    generar()
