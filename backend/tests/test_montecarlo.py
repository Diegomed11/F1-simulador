import csv
import json
import tempfile
import unittest
from pathlib import Path

from backend.pitwall.estado import crear_punto, leer_punto, reanudar_referencia
from backend.pitwall.montecarlo import Par, comparar, exportar, resumir
from backend.pitwall.simulacion import Compuesto, Configuracion, Pista, simular_carrera


class PruebasMonteCarlo(unittest.TestCase):
    def test_corte_antes_de_decidir_y_reanudacion_exacta_con_paradas_previas(self):
        config = Configuracion()
        previas = {3: Compuesto.INTERMEDIO, 14: Compuesto.SECO}
        posteriores = {18: Compuesto.INTERMEDIO, 26: Compuesto.SECO}
        carrera = simular_carrera(config, previas | posteriores, 42)
        punto = crear_punto(config, 42, 18, previas)
        leido = leer_punto(json.loads(json.dumps(punto.como_dict())))
        self.assertEqual(leido, punto)
        self.assertEqual(punto.estado.vuelta, 18)
        self.assertEqual(punto.estado.acumulado_s, carrera[16].acumulado_s)
        self.assertEqual((punto.estado.pista, punto.estado.compuesto, punto.estado.edad),
                         (carrera[17].pista, carrera[17].compuesto, carrera[17].edad))
        self.assertEqual(punto.estado.paradas_previas, 2)
        self.assertEqual(reanudar_referencia(leido, posteriores), carrera[17:])

    def test_corte_en_la_salida_y_en_la_ultima_vuelta(self):
        carrera = simular_carrera(Configuracion(), {}, 7)
        for vuelta in (1, 30):
            with self.subTest(vuelta=vuelta):
                punto = crear_punto(Configuracion(), 7, vuelta)
                self.assertEqual(reanudar_referencia(punto, {}), carrera[vuelta - 1:])

    def test_estrategias_identicas_empatan_en_cada_futuro(self):
        pares = comparar(crear_punto(Configuracion(), 42, 18), 18, 18, 100, 3)
        self.assertTrue(all(p.tiempo_a_s == p.tiempo_b_s and p.delta_s == 0 for p in pares))
        self.assertGreater(len({p.tiempo_a_s for p in pares}), 1)
        resumen = resumir(pares)
        self.assertEqual(resumen["ic95_media_s"], [0, 0])
        self.assertEqual(resumen["proporciones"]["empate"], 1)

    def test_diferencia_analitica_en_humedo_sin_incidentes(self):
        fija = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        punto = crear_punto(Configuracion(pista_inicial=Pista.HUMEDA, matriz=fija, tasa_incidentes=0), 1, 18)
        # Vueltas 19-20: A gana 5.16 y 5.10 s. En las diez últimas pierde 0.36 s por vuelta.
        self.assertTrue(all(p.delta_s == -6.66 for p in comparar(punto, 18, 20, 50, 11)))

    def test_repetir_semilla_reproduce_y_cambiar_etiquetas_invierte_los_pares(self):
        punto = crear_punto(Configuracion(), 42, 18)
        pares = comparar(punto, 18, 20, 60, 2026)
        self.assertEqual(pares, comparar(punto, 18, 20, 60, 2026))
        self.assertNotEqual(pares, comparar(punto, 18, 20, 60, 2027))
        inversos = comparar(punto, 20, 18, 60, 2026)
        for a, b in zip(pares, inversos, strict=True):
            self.assertEqual((a.tiempo_a_s, a.tiempo_b_s, a.delta_s),
                             (b.tiempo_b_s, b.tiempo_a_s, -b.delta_s))

    def test_estadisticas_sobre_diferencias_emparejadas(self):
        resumen = resumir([Par(1, 101, 104, -3), Par(2, 106, 103, 3), Par(3, 99, 99, 0)])
        self.assertEqual(resumen["delta_medio_s"], 0)
        self.assertEqual(resumen["conteos"], {"gana_a": 1, "gana_b": 1, "empate": 1})
        self.assertAlmostEqual(resumen["ic95_media_s"][1], 1.96 * 3 / 3**0.5)

    def test_informe_permite_reconstruir_cada_fila(self):
        punto = crear_punto(Configuracion(), 42, 18)
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "resultado"
            exportar(destino, punto, 18, 20, 12, 2026)
            info = json.loads((destino / "resumen.json").read_text(encoding="utf-8"))
            parametros = info["experimento"]
            pares = comparar(leer_punto(info["punto"]), parametros["parada_a"], parametros["parada_b"],
                             parametros["repeticiones"], parametros["semilla_mc"])
            with (destino / "pares.csv").open(encoding="utf-8", newline="") as archivo:
                filas = list(csv.DictReader(archivo))
            self.assertEqual(len(filas), len(pares))
            for fila, par in zip(filas, pares, strict=True):
                self.assertEqual([int(fila["repeticion"]), float(fila["tiempo_a_s"]),
                                  float(fila["tiempo_b_s"]), float(fila["delta_s"])],
                                 [par.repeticion, par.tiempo_a_s, par.tiempo_b_s, par.delta_s])
            self.assertEqual(resumir(pares), info["resumen"])
            self.assertTrue((destino / "diferencias.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
            with self.assertRaises(ValueError):
                exportar(destino, punto, 18, 20, 12, 2026)

    def test_rechaza_estado_inconsistente_y_comparaciones_fuera_del_tramo(self):
        punto = crear_punto(Configuracion(), 42, 18)
        datos = punto.como_dict()
        datos["estado"]["edad"] = 0
        with self.assertRaises(ValueError):
            leer_punto(datos)
        for argumentos in [(17, 20, 8, 0), (18, 31, 8, 0), (18, 20, 1, 0), (18, 20, 8, -1)]:
            with self.subTest(argumentos=argumentos), self.assertRaises(ValueError):
                comparar(punto, *argumentos)
        with self.assertRaises(ValueError):
            crear_punto(Configuracion(), 42, 18, {18: Compuesto.INTERMEDIO})
