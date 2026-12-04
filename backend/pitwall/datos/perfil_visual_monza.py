"""Regenera el avance visual dentro de cada sector a partir de car_data de OpenF1."""

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np


def generar():
    raiz = Path(__file__).resolve().parents[3]
    with Path(__file__).with_name("monza_2024_vueltas.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    perfiles = {}
    for vuelta in (1, 30):
        fila = next(
            r for r in filas if r["piloto"] == "LEC" and int(r["vuelta"]) == vuelta
        )
        inicio = datetime.fromisoformat(fila["inicio_openf1_utc"])
        sectores = [float(fila[f"s{s}"]) for s in (1, 2, 3)]
        query = urlencode(
            {
                "session_key": 9590,
                "driver_number": 16,
                "date>": (inicio - timedelta(seconds=2)).isoformat(),
                "date<": (inicio + timedelta(seconds=sum(sectores) + 2)).isoformat(),
            }
        )
        with urlopen(
            "https://api.openf1.org/v1/car_data?" + query, timeout=30
        ) as respuesta:
            datos = json.load(respuesta)
        t = [
            (datetime.fromisoformat(r["date"]) - inicio).total_seconds() for r in datos
        ]
        v = [r["speed"] for r in datos]
        for i, duracion in enumerate(sectores[:1] if vuelta == 1 else sectores):
            a = sum(sectores[:i])
            muestras = np.interp(np.linspace(a, a + duracion, 161), t, v)
            distancia = np.r_[0, np.cumsum((muestras[:-1] + muestras[1:]) / 2)]
            perfiles["salida" if vuelta == 1 else f"s{i + 1}"] = [
                round(d / distancia[-1], 7) for d in distancia
            ]
    (raiz / "assets/blender/perfil_monza.json").write_text(
        json.dumps(perfiles, separators=(",", ":")) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    generar()
