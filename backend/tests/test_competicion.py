import unittest
from collections import Counter

from backend.pitwall.api_monza import Corrida, Pregunta, decision, gran_premio
from backend.pitwall.competicion import Plan, comparar_politicas, correr, reservar_box
from backend.pitwall.trafico import calibrar


class GranPremioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carrera = correr()

    def test_bandera_retiros_y_orden_de_cruces(self):
        datos = self.carrera
        bandera = next(
            x["reloj_ms"]
            for x in datos["cruces"]
            if x["sector"] == 3 and x["vuelta"] == 53
        )
        for p, r in datos["resultado"].items():
            pasos = [x for x in datos["cruces"] if x["piloto"] == p]
            self.assertEqual(len(pasos), r["vueltas"] * 3)
            self.assertEqual(sum(x["parcial_ms"] for x in pasos), r["pista_ms"])
            if not r["causa_retiro"]:
                self.assertGreaterEqual(pasos[-1]["reloj_ms"], bandera)
                self.assertTrue(
                    all(x["reloj_ms"] < bandera for x in pasos[:-1] if x["sector"] == 3)
                )
            else:
                self.assertEqual(r["vuelta_retiro"], r["vueltas"] + 1)
        self.assertTrue(
            all(not d["pasa"] for d in datos["duelos"] if d["neutralizada"])
        )
        _, margen, validacion = calibrar()
        self.assertGreater(margen, 0)
        self.assertEqual(validacion["desde_vuelta_reserva"], 40)
        self.assertEqual(validacion["inversiones_reserva"], 4)

    def test_orden_individual_y_companeros_comparten_box(self):
        self.assertEqual(reservar_box(12500, 11200, 2500), (1300, 15000))
        self.assertEqual(reservar_box(12500, 14000, 2500), (0, 16500))
        plan = Plan((), False, (("LEC", 11, "HARD"), ("SAI", 12, "HARD")))
        c = correr(ambito="equipo", plan=plan, tasa=0)
        for p, n in (("LEC", 11), ("SAI", 12)):
            entrada = next(
                x
                for x in c["cruces"]
                if x["piloto"] == p and x["vuelta"] == n and x["sector"] == 3
            )
            salida = next(
                x
                for x in c["cruces"]
                if x["piloto"] == p and x["vuelta"] == n + 1 and x["sector"] == 1
            )
            self.assertEqual(entrada["contexto"], "entrada_pits")
            self.assertGreater(entrada["carril_ms"], entrada["servicio_ms"])
            self.assertEqual(
                (salida["contexto"], salida["compuesto"], salida["edad"]),
                ("salida_pits", "HARD", 0),
            )

    def test_ramificacion_conserva_pasado_y_cambia_solo_el_futuro(self):
        a = gran_premio(Corrida(desde=17))
        b = gran_premio(Corrida(desde=17, politica="B"))
        t = next(
            d["reloj_ms"]
            for d in a["decisiones"]
            if d["piloto"] == "LEC" and d["vuelta"] == 17
        )
        for tabla in ("decisiones", "cruces"):
            self.assertEqual(
                [d for d in a[tabla] if d["reloj_ms"] < t],
                [d for d in b[tabla] if d["reloj_ms"] < t],
            )
        q = Plan()
        mc = comparar_politicas("LEC", "equipo", q, q, 42, "variable", 0.08, 4, 17)
        self.assertEqual(mc["pares"], {"empate": 4})
        for dist in mc["politicas"]["A"]["distribucion"].values():
            self.assertEqual(sum(dist.values()), 4)
        self.assertEqual(mc["politicas"]["A"], mc["politicas"]["B"])

    def test_doble_parada_real_en_el_simulador(self):
        c = correr("NOR", "equipo", Plan(((1, "HARD"),), False), tasa=0)
        par = sorted(
            (
                x
                for x in c["cruces"]
                if x["piloto"] in ("NOR", "PIA")
                and x["vuelta"] == 1
                and x["contexto"] == "entrada_pits"
            ),
            key=lambda x: x["reloj_ms"],
        )
        self.assertEqual(len(par), 2)
        primero, segundo = par
        self.assertEqual(primero["cola_ms"], 0)
        self.assertEqual(
            segundo["cola_ms"],
            primero["reloj_ms"] + primero["servicio_ms"] - segundo["reloj_ms"],
        )
        self.assertGreater(segundo["cola_ms"], 0)

    def test_control_de_trafico_con_paradas_y_sanciones_reales(self):
        from backend.pitwall.parrilla import referencia

        c = correr(semilla=2024, calendario_real=True)

        def boxes(datos):
            return {
                (x["piloto"], x["vuelta"]): (x["carril_ms"], x["sancion_en_parada_ms"])
                for x in datos["cruces"]
                if x["contexto"] == "entrada_pits"
            }

        self.assertEqual(boxes(c), boxes(referencia()[-1]))
        self.assertEqual(c["resultado"]["RIC"]["ajuste_ms"], 15000)
        self.assertEqual(c["resultado"]["TSU"]["causa_retiro"], "abandono_historico")

    def test_grafo_y_escenario_humedo(self):
        d = decision(Pregunta(consultar_piloto="LEC", vuelta=1, clima="variable"))
        self.assertEqual(d["compatibles"], ["INTERMEDIATE"])
        self.assertIn("usaJuego", d["turtle"])
        self.assertEqual(d["observado"]["reloj_ms"], 0)
        c = correr(clima="variable", tasa=0)
        self.assertEqual(c["ambiente"][0]["superficie"], "humeda")
        self.assertTrue(any(e["superficie"] == "seca" for e in c["ambiente"]))
        self.assertTrue(all(e["leves"] == e["graves"] == 0 for e in c["ambiente"]))
        self.assertGreater(
            Counter(x["compuesto"] for x in c["cruces"])["INTERMEDIATE"], 0
        )
