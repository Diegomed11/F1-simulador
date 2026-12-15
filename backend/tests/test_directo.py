import unittest

from pydantic import ValidationError

from backend.pitwall.api import Inicio, app, coches, iniciar


class DirectoTest(unittest.TestCase):
    def test_contrato_minimo(self):
        self.assertEqual(
            set(app.openapi()["paths"]), {"/api/iniciar-monza", "/api/coches-monza"}
        )
        for cuerpo in (
            {"semilla": -1},
            {"semilla": 2**32},
            {"semilla": True},
            {"clima": "variable"},
        ):
            with self.assertRaises(ValidationError):
                Inicio(**cuerpo)

    def test_demo(self):
        c = iniciar(Inicio(semilla=949531))
        self.assertEqual(len(c["ambiente"]), 53)
        self.assertEqual([a["tipo"] for a in c["avisos"][:2]], ["choque", "averia"])
        self.assertEqual([a["piloto"] for a in c["avisos"][:2]], ["ALO", "PER"])
        self.assertTrue(3 < c["avisos"][0]["reloj_ms"] / 64000 < 5)
        self.assertTrue(6 < c["avisos"][1]["reloj_ms"] / 64000 < 8)
        self.assertEqual(c["ambiente"][3]["graves"], 1)
        self.assertEqual(c["markov"]["PER"]["pasos"][-1]["vuelta"], 6)
        self.assertEqual(c["resultado"]["ALO"]["causa_retiro"], "accidente")
        self.assertEqual(c["resultado"]["PER"]["causa_retiro"], "averia_mecanica")

    def test_tasas_coinciden_con_la_parrilla(self):
        parrilla = coches()
        self.assertEqual([p["cajon"] for p in parrilla], list(range(1, 21)))
        carrera = iniciar(Inicio(semilla=0))
        for p in parrilla:
            self.assertEqual(
                p["riesgo"], carrera["markov"][p["piloto"]]["matriz"][0][1]
            )
        self.assertEqual(carrera["tasa_incidentes"], 0.2)
