import unittest
from collections import Counter

from backend.pitwall.orden_monza import milisegundos
from backend.pitwall.parrilla import cargar, comparar


class ParrillaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = comparar()
        cls.vueltas = cargar("monza_2024_vueltas.csv")

    def test_todos_los_pasos_por_meta_reproducen_4a(self):
        pasos = {
            (x["piloto"], x["vuelta"]): x["reloj_ms"]
            for x in self.datos["observado"]["cruces"]
            if x["sector"] == 3
        }
        esperados = {
            (x["piloto"], int(x["vuelta"])): milisegundos(x["acumulado_pista_s"])
            for x in self.vueltas
            if x["completada"] == "1"
        }
        self.assertEqual(pasos, esperados)
        self.assertEqual(len(pasos), 1008)

    def test_pits_gomas_y_bandera(self):
        paradas = {
            (x["piloto"], int(x["vuelta"])): milisegundos(x["carril_oficial_s"])
            for x in self.vueltas
            if x["entrada_pits"] == "1"
        }
        juegos = {
            (x["piloto"], int(x["vuelta"])): x["compuesto"]
            for x in self.vueltas
            if x["salida_pits"] == "1"
        }
        for modo in ("observado", "simulado"):
            c = self.datos[modo]
            self.assertEqual(
                {
                    (x["piloto"], x["vuelta"]): x["carril_ms"]
                    for x in c["cruces"]
                    if x["contexto"] == "entrada_pits"
                },
                paradas,
            )
            self.assertEqual(
                {
                    (x["piloto"], x["vuelta"]): x["compuesto"]
                    for x in c["cruces"]
                    if x["contexto"] == "salida_pits"
                },
                juegos,
            )
            terminales = Counter(x["estado"] for x in c["cruces"])
            self.assertEqual((terminales["retirado"], terminales["meta"]), (1, 19))
            bandera = min(
                x["reloj_ms"]
                for x in c["cruces"]
                if (x["vuelta"], x["sector"]) == (53, 3)
            )
            self.assertTrue(
                all(
                    x["estado"] == "meta"
                    for x in c["cruces"]
                    if x["sector"] == 3 and x["reloj_ms"] >= bandera
                )
            )
            self.assertEqual(c["resultado"]["TSU"]["vueltas"], 7)
            self.assertIsNone(c["resultado"]["TSU"]["puesto"])
            self.assertEqual(c["resultado"]["RIC"]["ajuste_ms"], 15000)
            self.assertEqual(c["resultado"]["HUL"]["ajuste_ms"], 0)

    def test_cambios_con_contexto(self):
        eventos = self.datos["observado"]["cambios"]
        for esperado in [
            (22, 3, "PER", "VER", "pits"),
            (2, 1, "OCO", "TSU", "pista"),
            (53, 0, "COL", "RIC", "ajuste_final"),
        ]:
            self.assertIn(
                dict(zip(("vuelta", "sector", "gana", "pierde", "contexto"), esperado)),
                eventos,
            )
