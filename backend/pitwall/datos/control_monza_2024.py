"""Actualiza el extracto de dirección de carrera y meteorología usado por 4B."""

import json
import re
from pathlib import Path
from urllib.request import urlopen


def consultar(recurso):
    with urlopen(
        f"https://api.openf1.org/v1/{recurso}?session_key=9590", timeout=60
    ) as r:
        return json.load(r)


if __name__ == "__main__":
    control = consultar("race_control")
    clima = consultar("weather")
    eliminadas = []
    for r in control:
        if "DELETED" in r["message"]:
            # En estos mensajes OpenF1 guarda el dorsal en el texto.
            m = re.search(r"CAR (\d+) .*DELETED.*LAP (\d+)", r["message"])
            eliminadas.append([int(m[1]), int(m[2])])
    datos = dict(
        sesion=9590,
        azules=[
            [r["driver_number"], r["date"]] for r in control if r["flag"] == "BLUE"
        ],
        vueltas_eliminadas=eliminadas,
        muestras_meteorologicas=len(clima),
        muestras_con_lluvia=sum(r["rainfall"] > 0 for r in clima),
        neutralizaciones=[
            r["message"]
            for r in control
            if "SAFETY CAR" in r["message"] or r["flag"] == "RED"
        ],
    )
    Path(__file__).with_name("monza_2024_control.json").write_text(
        json.dumps(datos, indent=2) + "\n", encoding="utf-8"
    )
