import unittest

import numpy as np

from backend.pitwall.procesos import CongruencialLineal
from backend.pitwall.ritmo_seco import Modelo, leer_vueltas


class RitmoSecoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vueltas = leer_vueltas()
        cls.equipos = {v.piloto: v.equipo for v in cls.vueltas}

    def test_reserva_tanda_y_filtra_vueltas(self):
        ajuste = Modelo(
            [v for v in self.vueltas if (v.piloto, v.tanda) != ("VER", 2)], self.equipos
        )
        self.assertFalse(
            any(v.motivos or (v.piloto, v.tanda) == ("VER", 2) for v in ajuste.muestras)
        )
        self.assertEqual(sum("entrada_pits" in v.motivos for v in self.vueltas), 30)
        self.assertEqual(sum("salida_pits" in v.motivos for v in self.vueltas), 30)
        self.assertEqual(sum("vuelta_eliminada" in v.motivos for v in self.vueltas), 13)
        self.assertFalse(any(not v.motivos and v.piloto == "TSU" for v in self.vueltas))

    def test_estimacion_sin_muestras_y_semilla(self):
        modelo = Modelo(
            [v for v in self.vueltas if v.compuesto != "SOFT"], self.equipos
        )
        caso = ("TSU", "SOFT", 1, 35)
        np.testing.assert_allclose(
            modelo.predecir(*caso), modelo.predecir("TSU", "MEDIUM", 1, 35)
        )
        a = modelo.simular(*caso, CongruencialLineal(42))
        b = modelo.simular(*caso, CongruencialLineal(42))
        np.testing.assert_array_equal(a, b)
        self.assertTrue(all(a > 0))
