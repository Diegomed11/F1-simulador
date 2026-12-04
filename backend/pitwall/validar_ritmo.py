"""Exporta etiquetas y predicciones fuera de muestra para cada tanda de Monza."""

import csv
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from .ritmo_seco import Modelo, leer_vueltas

DESTINO = Path(__file__).resolve().parents[2] / "ejemplos" / "ritmo_monza_2024"


def metricas(grupo):
    real, pred, base = np.array(grupo).transpose(1, 0, 2)
    error = pred - real
    return [
        len(grupo),
        *np.mean(abs(error), axis=0),
        *np.mean(error, axis=0),
        *np.mean(abs(base - real), axis=0),
        np.mean(abs(error.sum(axis=1))),
        np.mean(abs((base - real).sum(axis=1))),
        np.median(real.sum(axis=1)),
        np.median(pred.sum(axis=1)),
        np.std(real.sum(axis=1)),
        np.std(pred.sum(axis=1)),
    ]


def exportar(destino=DESTINO):
    vueltas = leer_vueltas()
    equipos = {v.piloto: v.equipo for v in vueltas}
    tandas = sorted({(v.piloto, v.tanda) for v in vueltas if v.tanda})
    grupos = defaultdict(list)
    filas = []
    for piloto, tanda in tandas:
        reserva = [v for v in vueltas if (v.piloto, v.tanda) == (piloto, tanda)]
        modelo = Modelo(
            [v for v in vueltas if (v.piloto, v.tanda) != (piloto, tanda)], equipos
        )
        for v in reserva:
            fila = dict(
                piloto=piloto,
                vuelta=v.numero,
                tanda=tanda,
                compuesto=v.compuesto,
                edad=v.edad,
                gap_min_s=v.gap,
                etiquetas="|".join(v.motivos) or "libre",
            )
            if not v.motivos:
                pred = modelo.predecir(piloto, v.compuesto, v.edad, v.numero)
                base = modelo.referencia(v.compuesto)
                for clave in [
                    ("total", "todos"),
                    ("piloto", piloto),
                    ("compuesto", v.compuesto),
                    ("piloto_compuesto", f"{piloto}/{v.compuesto}"),
                ]:
                    grupos[clave].append((v.sectores, pred, base))
                propios = [
                    x
                    for x in modelo.muestras
                    if x.piloto == piloto and x.compuesto == v.compuesto
                ]
                fila["n_ajuste_piloto_compuesto"] = len(propios)
                fila["n_ajuste_compuesto"] = sum(
                    x.compuesto == v.compuesto for x in modelo.muestras
                )
                for i in range(3):
                    fila[f"s{i + 1}_real"] = v.sectores[i]
                    fila[f"s{i + 1}_estimado"] = round(pred[i], 4)
                    fila[f"s{i + 1}_base"] = round(base[i], 4)
            filas.append(fila)
    for v in vueltas:
        if not v.tanda:
            filas.append(
                dict(piloto=v.piloto, vuelta=v.numero, etiquetas="|".join(v.motivos))
            )
    destino.mkdir(parents=True, exist_ok=True)
    with (destino / "vueltas.csv").open("w", encoding="utf-8", newline="") as f:
        campos = list(dict.fromkeys(k for fila in filas for k in fila))
        w = csv.DictWriter(f, campos, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(filas, key=lambda r: (r["piloto"], r["vuelta"])))
    for piloto in equipos:
        grupos.setdefault(("piloto", piloto), [])
    with (destino / "errores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "grupo",
                "valor",
                "vueltas",
                *[f"{m}_s{i}" for m in ("mae", "sesgo", "mae_base") for i in (1, 2, 3)],
                "mae_vuelta",
                "mae_base_vuelta",
                "mediana_real",
                "mediana_estimada",
                "desv_real",
                "desv_estimada",
            ]
        )
        for (tipo, nombre), grupo in sorted(grupos.items()):
            if not grupo:
                w.writerow([tipo, nombre, 0, *([""] * 15)])
                continue
            n, *valores = metricas(grupo)
            w.writerow([tipo, nombre, n, *[f"{x:.4f}" for x in valores]])
    print(len(tandas), "tandas,", len(grupos["total", "todos"]), "vueltas evaluadas")
    print(dict(Counter(m for v in vueltas for m in v.motivos)))


if __name__ == "__main__":
    exportar()
