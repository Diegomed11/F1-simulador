import unittest
from collections import Counter

from backend.pitwall.orden_monza import milisegundos
from backend.pitwall.parrilla import cargar, comparar


class ParrillaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.datos = comparar("sin_fallas")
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

    def test_tasa_comun_y_todas_las_tasas_de_equipo(self):
        from backend.pitwall.parrilla import EQUIPOS, riesgos_por_piloto, referencia

        base = comparar("parrilla")
        self.assertEqual(base["fiabilidad"], "parrilla")
        self.assertTrue(
            all(
                f["p_por_vuelta"] == base["tasas"]["TOTAL"] for f in base["comparacion"]
            )
        )
        propios = comparar("equipos", 42)
        self.assertEqual(base["observado"], propios["observado"])
        for fila in propios["comparacion"]:
            self.assertEqual(
                fila["p_por_vuelta"], base["tasas"][EQUIPOS[fila["equipo"]]]
            )
            comun = base["simulado"]["resultado"][fila["piloto"]]
            self.assertEqual(fila["puesto_tasa_comun"], comun["puesto"])
            self.assertEqual(fila["causa_retiro_comun"], comun["causa_retiro"])
            self.assertEqual(fila["vuelta_retiro_comun"], comun["vuelta_retiro"])
        coches = referencia()[0]
        for equipo in EQUIPOS.values():
            self.assertEqual(
                set(riesgos_por_piloto(coches, equipo, base["tasas"]).values()),
                {base["tasas"][equipo]},
            )
        self.assertEqual(comparar("mclaren", 777)["simulado"], self.datos["simulado"])

    def test_cada_inscripcion_usa_su_historial_y_el_de_su_constructor(self):
        datos = comparar()
        self.assertEqual(datos["fiabilidad"], "coches")
        filas = {f["piloto"]: f for f in datos["comparacion"]}
        self.assertEqual(len({f["dorsal"] for f in filas.values()}), 20)
        for f in filas.values():
            self.assertGreater(f["p_por_vuelta"], 0)
            self.assertAlmostEqual(f["fiabilidad_por_vuelta"] + f["p_por_vuelta"], 1)
        # Ferrari incluye a Bearman en el historial del constructor.
        for piloto, fallas, vueltas in [("LEC", 1, 887), ("SAI", 0, 849)]:
            f = filas[piloto]
            self.assertEqual(
                (f["fallas_previas"], f["vueltas_en_riesgo_previas"]), (fallas, vueltas)
            )
            resto = (9 - 1) / (17113 - 1786)
            constructor = (1 - fallas + 849 * resto) / (1786 - vueltas + 849)
            p = (fallas + 849 * constructor) / (vueltas + 849)
            self.assertAlmostEqual(f["p_por_vuelta"], p)
        self.assertGreater(filas["LEC"]["p_por_vuelta"], filas["SAI"]["p_por_vuelta"])

        # Colapinto debuta sin heredar como propias las vueltas de Sargeant.
        col = filas["COL"]
        self.assertEqual(
            (col["fallas_previas"], col["vueltas_en_riesgo_previas"]), (0, 0)
        )
        self.assertAlmostEqual(
            col["p_por_vuelta"], (849 * 9 / (17113 - 1596)) / (1596 + 849)
        )

    def test_riesgo_individual_no_modifica_los_sorteos_del_companero(self):
        from backend.pitwall.parrilla import carrera, referencia, perfiles_mecanicos

        coches, ajustes, modelo, perdidas, _, _ = referencia()
        riesgos = {
            p: f["p_averia_estimada"] for p, f in perfiles_mecanicos(coches).items()
        }
        habitual = comparar()["simulado"]
        riesgos["SAI"] = 1
        variante = carrera(coches, ajustes, modelo, perdidas, True, riesgos, 42)
        self.assertEqual(variante["resultado"]["SAI"]["vuelta_retiro"], 1)
        self.assertIsNone(habitual["resultado"]["SAI"]["vuelta_retiro"])
        self.assertEqual(variante["resultado"]["LEC"], habitual["resultado"]["LEC"])

    def test_retiro_absorbente_con_tasa_real(self):
        reloj = comparar()["simulado"]
        lec = reloj["resultado"]["LEC"]
        self.assertEqual(
            (lec["causa_retiro"], lec["vuelta_retiro"], lec["vueltas"]),
            ("averia_mecanica", 36, 35),
        )
        pasos = [x for x in reloj["cruces"] if x["piloto"] == "LEC"]
        self.assertEqual(len(pasos), 3 * 35)
        self.assertEqual(
            (pasos[-1]["vuelta"], pasos[-1]["sector"], pasos[-1]["reloj_ms"]),
            (35, 3, lec["pista_ms"]),
        )
        self.assertFalse(
            any(
                x["vuelta"] >= 36 and "LEC" in (x["gana"], x["pierde"])
                for x in reloj["cambios"]
            )
        )

    def test_abandono_forzado_antes_de_entrar_a_pits(self):
        from unittest.mock import Mock
        from backend.pitwall.parrilla import referencia, trayectoria

        coches, _, modelo, perdidas, _, _ = referencia()
        # La primera parada de LEC está prevista al final de V15.
        rng = Mock()
        rng.random.side_effect = [0.9] * 14 + [0.01]
        pasos, causa = trayectoria(coches["LEC"], modelo, perdidas, True, 0.1, rng)
        self.assertEqual(causa, "averia_mecanica")
        self.assertEqual(len(pasos), 42)
        self.assertEqual((pasos[-1].vuelta, pasos[-1].sector), (14, 3))
        self.assertTrue(all(p.carril_ms == 0 for p in pasos))
        self.assertEqual(rng.random.call_count, 15)

    def test_un_doblado_que_ya_tomo_la_bandera_no_puede_retirarse(self):
        from backend.pitwall.parrilla import Paso, cerrar_carrera

        meta = Paso("NOR", 53, 3, 20, 100, "HARD", 30, "pista")
        doblado = Paso("BOT", 52, 3, 21, 101, "HARD", 29, "pista")
        caminos = {"NOR": [meta], "BOT": [doblado]}
        retiros = {"BOT": "averia_mecanica"}  # Sorteo previsto para V53.
        cerrar_carrera(caminos, retiros)
        self.assertEqual(caminos["BOT"], [doblado])
        self.assertNotIn("BOT", retiros)

    def test_fallo_en_primera_vuelta_sin_cruces_ni_ganador(self):
        from backend.pitwall.parrilla import referencia, carrera

        coches, ajustes, modelo, perdidas, _, _ = referencia()
        reloj = carrera(
            coches, ajustes, modelo, perdidas, True, dict.fromkeys(coches, 1), 42
        )
        self.assertEqual(reloj["cruces"], [])
        self.assertEqual(reloj["cambios"], [])
        self.assertEqual(len(reloj["resultado"]), 20)
        for r in reloj["resultado"].values():
            self.assertEqual(
                (r["vueltas"], r["total_ms"], r["vuelta_retiro"]), (0, 0, 1)
            )
            self.assertIsNone(r["puesto"])
            self.assertIsNone(r["brecha_ms"])
