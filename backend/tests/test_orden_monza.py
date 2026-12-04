import unittest

from backend.pitwall.orden_monza import observaciones


class OrdenMonzaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filas = list(observaciones())

    def test_parada_de_verstappen_queda_separada(self):
        (caso,) = [
            r
            for r in self.filas
            if (r["vuelta"], r["sector"], r["delante"], r["detras"])
            == (22, 3, "VER", "PER")
        ]
        self.assertEqual((caso["gap_inicio_ms"], caso["gap_fin_ms"]), (3178, -840))
        self.assertEqual((caso["inversion"], caso["vuelta_de_pits"]), (1, 1))

    def test_denominador_incluye_parejas_sin_inversion(self):
        muestra = [
            r
            for r in self.filas
            if r["gap_inicio_ms"] <= 1000 and not r["vuelta_de_pits"]
        ]
        self.assertEqual(len(muestra), 545)
        self.assertEqual(sum(r["inversion"] for r in muestra), 37)
        self.assertTrue(all(r["vuelta"] >= 2 for r in muestra))
