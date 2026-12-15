import math
import unittest
from statistics import mean, pvariance

from backend.pitwall.procesos import (
    Bernoulli,
    CadenaMarkov,
    CongruencialLineal,
    Estado,
    Poisson,
)


class ProcesosTest(unittest.TestCase):
    def test_secuencia_de_la_practica(self):
        rng = CongruencialLineal(12345)
        self.assertEqual(
            [rng.next_int() for _ in range(5)],
            [87628868, 71072467, 2332836374, 2726892157, 3908547000],
        )
        self.assertEqual(CongruencialLineal(0).random(), 1013904223 / 2**32)
        for mala in (-1, 2**32, 0.5, True):
            with self.assertRaises(ValueError):
                CongruencialLineal(mala)

    def test_bernoulli_en_el_umbral(self):
        ley = Bernoulli(0.25)
        self.assertEqual(ley.sample(math.nextafter(0.75, 0)), 0)
        self.assertEqual(ley.sample(0.75), 1)
        self.assertEqual(Bernoulli(0).sample(0.9999999), 0)
        self.assertEqual(Bernoulli(1).sample(0), 1)

    def test_parametros_y_uniformes_invalidos(self):
        for x in (-0.01, 1.1, math.nan, math.inf):
            with self.assertRaises(ValueError):
                CadenaMarkov(x)
            with self.assertRaises(ValueError):
                Poisson(0.2).sample(x)
        for tasa in (-1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                Poisson(tasa)

    def test_tabla_poisson_e_inversa(self):
        for tasa in (0, 0.2, 1, 10):
            ley = Poisson(tasa)
            anterior = 0
            for f in ley.tabla:
                self.assertAlmostEqual(
                    f.probabilidad, math.exp(-tasa) * tasa**f.k / math.factorial(f.k)
                )
                self.assertEqual(f.desde, anterior)
                self.assertEqual(ley.sample(f.desde), f.k)
                anterior = f.hasta
            self.assertGreater(anterior, 1 - 2**-32)
            self.assertEqual(ley.sample(1 - 2**-32), len(ley.tabla) - 1)

    def test_momentos_poisson_con_semilla_fija(self):
        rng = CongruencialLineal(12345)
        ley = Poisson(0.2)
        muestra = [ley.sample(rng.random()) for _ in range(100000)]
        self.assertAlmostEqual(mean(muestra), 0.2, delta=0.006)
        self.assertAlmostEqual(pvariance(muestra), 0.2, delta=0.009)

    def test_markov_absorbente_y_matriz_estocastica(self):
        cadena = CadenaMarkov(0.25)
        self.assertEqual(cadena.matriz, ((0.75, 0.25), (0, 1)))
        self.assertTrue(all(sum(f) == 1 for f in cadena.matriz))
        self.assertEqual(cadena.avanzar(0.74), Estado.OPERATIVO)
        self.assertEqual(cadena.avanzar(0.75), Estado.RETIRADO)
        self.assertEqual(cadena.avanzar(0), Estado.RETIRADO)
        self.assertEqual(CadenaMarkov(0).avanzar(0.999999), Estado.OPERATIVO)
        self.assertEqual(CadenaMarkov(1).avanzar(0), Estado.RETIRADO)
