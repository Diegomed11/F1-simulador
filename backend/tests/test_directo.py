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
        lluvia = carrera["avisos"][0]
        self.assertEqual(lluvia["titulo"], "Empieza a llover")
        seca = iniciar(Inicio(semilla=4))
        self.assertEqual({v["superficie"] for v in seca["ambiente"]}, {"seca"})
        self.assertEqual(
            lluvia["reloj_ms"],
            min(
                x["reloj_ms"]
                for x in carrera["cruces"]
                if x["vuelta"] == 1 and x["sector"] == 3
            ),
        )

    def test_radios_consecutivas_conservan_el_pasado_y_cambian_la_carrera(self):
        carrera = iniciar(Inicio(**self.base))
        t = carrera["avisos"][0]["reloj_ms"] + 1000
        q = Cambio(
            **self.base,
            coche="LEC",
            anteriores=[],
            reloj_ms=t,
            compuesto="INTERMEDIATE",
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
                and x["compuesto"] == "INTERMEDIATE"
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
