import unittest

from backend.pitwall.competicion import correr
from backend.pitwall.procesos import CongruencialLineal


class CompeticionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carrera = correr(949531)

    def test_bloques_y_umbrales_se_pueden_reconstruir(self):
        c = self.carrera
        rng = CongruencialLineal(c["semilla"])
        for f in c["ambiente"]:
            self.assertEqual(f["u"], rng.random())
            k = f["leves"] + f["graves"]
            self.assertLessEqual(c["poisson"][k]["desde"], f["u"])
            self.assertLess(f["u"], c["poisson"][k]["hasta"])
        u = [rng.random() for _ in range(53 * 20)]
        self.assertEqual(c["markov"]["PER"]["pasos"][-1]["u"], u[5 * 20 + 7])
        self.assertEqual(c["ambiente"][3]["gravedad"][0]["u"], rng.random())

    def test_traza_corresponde_a_cruces_y_retiros(self):
        for c in (self.carrera, correr(8), correr(42)):
            for piloto, datos in c["markov"].items():
                resultado = c["resultado"][piloto]
                meta = [0] + [
                    x["reloj_ms"]
                    for x in c["cruces"]
                    if x["piloto"] == piloto and x["sector"] == 3
                ]
                falla = resultado["causa_retiro"] == "averia_mecanica"
                self.assertEqual(
                    [x["reloj_ms"] for x in datos["pasos"]],
                    meta if falla else meta[:-1],
                )
                self.assertEqual(sum(x["destino"] for x in datos["pasos"]), int(falla))
                for paso in datos["pasos"]:
                    self.assertEqual(
                        paso["destino"], int(paso["u"] >= datos["matriz"][0][0])
                    )

    def test_cruces_ordenados_y_clasificacion(self):
        c = self.carrera
        tiempos = [x["reloj_ms"] for x in c["cruces"]]
        self.assertEqual(tiempos, sorted(tiempos))
        ganadores = [r for r in c["resultado"].values() if r["puesto"] == 1]
        self.assertEqual(len(ganadores), 1)
        self.assertEqual(ganadores[0]["vueltas"], 53)
        self.assertEqual(ganadores[0]["brecha_ms"], 0)
        self.assertTrue(all(x["parcial_ms"] > 0 for x in c["cruces"]))

    def test_secuencia_reproducible_sin_cache(self):
        self.assertEqual(self.carrera, correr(949531))
        self.assertNotEqual(self.carrera["ambiente"], correr(0)["ambiente"])
