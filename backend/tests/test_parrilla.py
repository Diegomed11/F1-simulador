import unittest

from backend.pitwall.competicion import base
from backend.pitwall.parrilla import cargar_vueltas, perfiles_mecanicos


class ParrillaTest(unittest.TestCase):
    def test_fiabilidad_y_salida(self):
        inscritos, _, _, _, paradas, _ = base()
        historico = perfiles_mecanicos(cargar_vueltas())
        self.assertNotEqual(inscritos["LEC"]["riesgo"], inscritos["SAI"]["riesgo"])
        for p, d in inscritos.items():
            self.assertEqual(d["riesgo"], min(1, 4 * historico[p]["p_averia_estimada"]))
            self.assertTrue(all(x > 0 for x in d["salida"]))
            self.assertTrue(paradas[p])
        self.assertEqual(paradas["LEC"], {15: "HARD"})
