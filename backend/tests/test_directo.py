import unittest

from fastapi import HTTPException
from backend.pitwall.directo import Cambio, Inicio, coches, iniciar, ordenar


class DirectoTest(unittest.TestCase):
    def setUp(self):
        self.base = dict(semilla=42, piloto="LEC", ambito="piloto")

    def test_salida_y_alertas(self):
        grid = coches()
        self.assertEqual([f["cajon"] for f in grid], list(range(1, 21)))
        self.assertNotEqual(grid[3]["riesgo"], grid[4]["riesgo"])
        lec = next(f["historico"] for f in grid if f["piloto"] == "LEC")
        self.assertEqual(lec["puesto"], 1)
        self.assertEqual(lec["paradas"], [15])
        self.assertEqual([t["vueltas"] for t in lec["tandas"]], [15, 38])
        self.assertEqual(sum(len(f["historico"]["paradas"]) for f in grid), 30)
        carrera = iniciar(Inicio(**self.base))
        self.assertEqual(carrera["ambiente"][0]["superficie"], "seca")
        self.assertTrue(all(v["superficie"] == "seca" for v in carrera["ambiente"]))

    def test_simulador_seco_automatico_y_reproducible(self):
        for semilla in (14, 42, 63):
            c = iniciar(Inicio(semilla=semilla))
            self.assertEqual(c["seleccion"], [])
            self.assertEqual(c["ordenes"], [])
            self.assertEqual(c["tasa_incidentes"], 0.20)
            self.assertEqual(len(c["ambiente"]), 53)
            self.assertEqual({v["superficie"] for v in c["ambiente"]}, {"seca"})
            self.assertFalse(any(a["tipo"] == "clima" for a in c["avisos"]))
            self.assertTrue(any(x["contexto"] == "entrada_pits" for x in c["cruces"]))
            self.assertFalse(any(x["compuesto"] == "INTERMEDIATE" for x in c["cruces"]))
        demo = iniciar(Inicio(semilla=1552))
        self.assertEqual(demo["ambiente"][3]["graves"], 1)
        self.assertEqual(demo["resultado"]["ALO"]["causa_retiro"], "accidente")
        self.assertEqual(demo["resultado"]["PER"]["causa_retiro"], "averia_mecanica")
        sucesos = [e for e in demo["avisos"] if e["tipo"] in ("choque", "averia")]
        self.assertEqual([e["piloto"] for e in sucesos[:2]], ["ALO", "PER"])
        self.assertTrue(3 < sucesos[0]["reloj_ms"] / 64000 < 5)
        self.assertTrue(6 < sucesos[1]["reloj_ms"] / 64000 < 8)
        self.assertEqual(demo, iniciar(Inicio(semilla=1552)))

    def test_riesgo_elevado_solo_en_carrera_automatica(self):
        manual = iniciar(Inicio(**self.base))
        demo = iniciar(Inicio(semilla=42))
        self.assertEqual(manual["tasa_incidentes"], 0.08)
        original = {d["piloto"]: d["riesgo"] for d in manual["inscritos"]}
        esperado = {p: 4 * riesgo for p, riesgo in original.items()}
        for tabla in (coches(), demo["inscritos"]):
            self.assertEqual({d["piloto"]: d["riesgo"] for d in tabla}, esperado)

    def test_radios_consecutivas_conservan_el_pasado_y_cambian_la_carrera(self):
        carrera = iniciar(Inicio(**self.base))
        t = min(x["reloj_ms"] for x in carrera["cruces"] if x["sector"] == 3) + 1000
        q = Cambio(
            **self.base,
            coche="LEC",
            anteriores=[],
            reloj_ms=t,
            compuesto="HARD",
        )
        tras = ordenar(q)
        self.assertEqual(tras["ordenes"][0].vuelta, 2)
        pasados = lambda c, ms: [x for x in c["cruces"] if x["reloj_ms"] <= ms]
        self.assertEqual(pasados(carrera, t), pasados(tras, t))
        self.assertNotEqual(
            carrera["resultado"]["LEC"]["pista_ms"],
            tras["resultado"]["LEC"]["pista_ms"],
        )
        self.assertTrue(
            any(
                x["piloto"] == "LEC"
                and x["vuelta"] == 3
                and x["contexto"] == "salida_pits"
                and x["compuesto"] == "HARD"
                for x in tras["cruces"]
            )
        )
        t2 = next(
            x["reloj_ms"]
            for x in tras["cruces"]
            if x["piloto"] == "LEC" and x["vuelta"] == 14 and x["sector"] == 2
        )
        ajuste = ordenar(
            q.model_copy(
                update=dict(
                    anteriores=tras["ordenes"],
                    reloj_ms=t2,
                    vuelta=15,
                    compuesto="SEGUIR",
                )
            )
        )
        self.assertEqual(pasados(tras, t2), pasados(ajuste, t2))
        self.assertFalse(
            any(
                x["piloto"] == "LEC"
                and x["vuelta"] == 15
                and x["contexto"] == "entrada_pits"
                for x in ajuste["cruces"]
            )
        )
        self.assertEqual(ajuste["semilla"], 42)
        self.assertNotEqual(
            [
                (x["piloto"], x["puesto_cruce"])
                for x in carrera["cruces"]
                if x["vuelta"] == 3 and x["sector"] == 1
            ],
            [
                (x["piloto"], x["puesto_cruce"])
                for x in tras["cruces"]
                if x["vuelta"] == 3 and x["sector"] == 1
            ],
        )

    def test_cierre_de_entrada_y_control_de_equipo(self):
        carrera = iniciar(Inicio(**self.base))
        t = next(
            x["reloj_ms"]
            for x in carrera["cruces"]
            if x["piloto"] == "LEC" and x["sector"] == 2
        )
        q = Cambio(
            **self.base, coche="LEC", anteriores=[], reloj_ms=t, compuesto="MEDIUM"
        )
        for cambios in (
            dict(vuelta=1),
            dict(coche="SAI"),
            dict(reloj_ms=carrera["resultado"]["LEC"]["pista_ms"]),
        ):
            with self.assertRaises(HTTPException):
                ordenar(q.model_copy(update=cambios))
        self.assertEqual(
            ordenar(q.model_copy(update=dict(coche="SAI", ambito="equipo")))["ordenes"][
                0
            ].piloto,
            "SAI",
        )

    def test_choques_y_averias_cierran_el_registro(self):
        for semilla, tipo in ((2, "choque"), (5, "averia")):
            c = iniciar(Inicio(semilla=semilla))
            evento = next(e for e in c["avisos"] if e["tipo"] == tipo)
            p = evento["piloto"]
            r = c["resultado"][p]
            pasos = [x for x in c["cruces"] if x["piloto"] == p]
            self.assertEqual(pasos[-1]["estado"], "retirado")
            self.assertEqual(pasos[-1]["reloj_ms"], r["pista_ms"])
            self.assertLessEqual(evento["reloj_ms"], r["pista_ms"])
            self.assertGreater(max(x["reloj_ms"] for x in c["cruces"]), r["pista_ms"])
