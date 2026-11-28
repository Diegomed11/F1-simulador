import math
import unittest

from backend.pitwall.simulacion import Compuesto, Configuracion, Pista, simular_carrera


IDENTIDAD = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


class PruebasCarrera(unittest.TestCase):
    def test_repetir_semilla_reproduce_toda_la_carrera(self):
        config = Configuracion(vueltas=12)
        estrategia = {4: Compuesto.INTERMEDIO}
        carrera = simular_carrera(config, estrategia, 42)
        self.assertEqual(carrera, simular_carrera(config, estrategia, 42))
        self.assertNotEqual(carrera, simular_carrera(config, estrategia, 43))

    def test_matriz_identidad_y_tasa_cero(self):
        for inicial in Pista:
            with self.subTest(inicial=inicial):
                config = Configuracion(vueltas=30, tasa_incidentes=0, pista_inicial=inicial, matriz=IDENTIDAD)
                carrera = simular_carrera(config, {}, 18)
                self.assertTrue(all(v.pista == inicial for v in carrera))
                self.assertTrue(all(v.leves == v.graves == 0 for v in carrera))

    def test_transicion_tiene_lugar_entre_vueltas(self):
        ciclo = ((0, 1, 0), (0, 0, 1), (1, 0, 0))
        carrera = simular_carrera(Configuracion(vueltas=4, matriz=ciclo), {}, 0)
        self.assertEqual([v.pista for v in carrera], [Pista.SECA, Pista.HUMEDA, Pista.MOJADA, Pista.SECA])

    def test_parada_cobra_ahora_y_cambia_el_juego_despues(self):
        config = Configuracion(vueltas=6, tasa_incidentes=0, matriz=IDENTIDAD)
        base = simular_carrera(config, {}, 7)
        carrera = simular_carrera(config, {3: Compuesto.INTERMEDIO, 5: Compuesto.INTERMEDIO}, 7)
        self.assertEqual(carrera[:2], base[:2])
        tercera, cuarta = carrera[2:4]
        self.assertEqual(tercera.sectores_s, base[2].sectores_s)
        self.assertEqual((tercera.compuesto, tercera.edad), (Compuesto.SECO, 2))
        self.assertEqual(tercera.monta_al_final, cuarta.compuesto)
        self.assertEqual((cuarta.compuesto, cuarta.edad), (Compuesto.INTERMEDIO, 0))
        self.assertEqual(carrera[5].edad, 0)  # Juego fresco incluso con el mismo compuesto.
        self.assertTrue(2 <= tercera.servicio_s <= 4.5)
        self.assertAlmostEqual(tercera.tiempo_s - base[2].tiempo_s, 18 + tercera.servicio_s)
        self.assertAlmostEqual(carrera[-1].acumulado_s, sum(v.tiempo_s for v in carrera))
        for v in carrera:
            self.assertEqual(len(v.sectores_s), 3)
            self.assertTrue(all(s > 0 for s in v.sectores_s))
            self.assertAlmostEqual(v.tiempo_s, sum(v.sectores_s) + v.transito_s + v.servicio_s)

    def test_desgaste_con_el_mismo_compuesto(self):
        config = Configuracion(vueltas=3, tasa_incidentes=0, matriz=IDENTIDAD)
        usado = simular_carrera(config, {}, 9)
        fresco = simular_carrera(config, {2: Compuesto.SECO}, 9)
        self.assertAlmostEqual(usado[2].tiempo_s - fresco[2].tiempo_s, 2 * 0.12)

    def test_decision_no_altera_entorno_ni_muestras_de_servicio(self):
        config = Configuracion(vueltas=60, tasa_incidentes=0.6)
        a = simular_carrera(config, {2: Compuesto.INTERMEDIO, 9: Compuesto.SECO}, 77)
        b = simular_carrera(config, {5: Compuesto.INTERMEDIO, 25: Compuesto.SECO}, 77)
        self.assertEqual([(v.pista, v.leves, v.graves) for v in a],
                         [(v.pista, v.leves, v.graves) for v in b])
        self.assertEqual([v.servicio_s for v in a if v.monta_al_final],
                         [v.servicio_s for v in b if v.monta_al_final])

    def test_solo_los_graves_neutralizan_y_reducen_el_coste_de_parar(self):
        config = Configuracion(vueltas=40, tasa_incidentes=2, matriz=IDENTIDAD)
        paradas = {i: Compuesto.SECO for i in range(1, 41)}
        con = simular_carrera(config, paradas, 123)
        sin = simular_carrera(Configuracion(vueltas=40, tasa_incidentes=0, matriz=IDENTIDAD), paradas, 123)
        self.assertTrue(any(v.graves for v in con))
        self.assertTrue(any(v.leves and not v.graves for v in con))
        for v, base in zip(con, sin, strict=True):
            self.assertEqual(v.transito_s, 10 if v.graves else 18)
            self.assertAlmostEqual(sum(v.sectores_s) - sum(base.sectores_s),
                                   1.2 * v.leves + (12 if v.graves else 0), delta=0.0031)

    def test_conteo_poisson_en_muchas_carreras(self):
        config = Configuracion(vueltas=30, tasa_incidentes=0.4)
        observado = sum(v.leves + v.graves for semilla in range(200)
                        for v in simular_carrera(config, {}, semilla))
        esperado = 200 * config.vueltas * config.tasa_incidentes
        self.assertLess(abs(observado - esperado), 5 * math.sqrt(esperado))

    def test_rechaza_configuraciones_y_estrategias_invalidas(self):
        for parametros in ({"vueltas": 0}, {"tasa_incidentes": -1}, {"tasa_incidentes": math.nan},
                           {"matriz": ((1, 0),)}, {"matriz": ((1, 1, 0),) * 3},
                           {"matriz": ((2, -1, 0),) * 3}):
            with self.subTest(parametros=parametros), self.assertRaises(ValueError):
                Configuracion(**parametros)
        for estrategia, semilla in (({0: Compuesto.SECO}, 0), ({31: Compuesto.SECO}, 0),
                                    ({2: "desconocido"}, 0), ({}, -1)):
            with self.subTest(estrategia=estrategia, semilla=semilla), self.assertRaises(ValueError):
                simular_carrera(Configuracion(), estrategia, semilla)
