"""El material para clase debe reproducir los valores que entrega FastAPI."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from backend.pitwall import exposicion
from backend.pitwall.api import simular
from backend.pitwall.procesos import SEMILLA_DEMO


def ejecutar(archivo, *argumentos):
    ruta = Path(exposicion.__file__).with_name(archivo + ".py")
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(ruta), *argumentos],
        cwd=ruta.parent,
        check=True,
        capture_output=True,
        encoding="utf-8",
    ).stdout


class ExposicionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.carrera = simular(SEMILLA_DEMO)

    def test_fiabilidad_veinte_matrices_y_filtro(self):
        salida = ejecutar("fiabilidad")
        tabla, matrices = salida.split("Matrices de transición")
        self.assertEqual(matrices.count("De / a"), 20)
        for piloto, registro in self.carrera["markov"].items():
            activo, riesgo = registro["matriz"][0]
            fila = next(l for l in tabla.splitlines() if l.startswith(piloto))
            self.assertEqual(fila.split()[-2:], [f"{riesgo:.6%}", f"{activo:.6%}"])
            bloque = matrices.split(f"{piloto} | ")[1].splitlines()
            for i, fila in enumerate(registro["matriz"]):
                self.assertEqual(bloque[i + 2].split()[1:], [f"{v:.9f}" for v in fila])
        per = ejecutar("fiabilidad", "--piloto", "per")
        self.assertEqual(per.count("De / a"), 1)
        self.assertIn("PER |", per)

    def test_poisson_intervalos_y_numeros_del_generador(self):
        generador = ejecutar("procesos")
        salida = ejecutar("poisson")
        for fila in self.carrera["poisson"]:
            self.assertIn(f"[{fila['desde']:.11f}, {fila['hasta']:.11f})", salida)
        for fila in self.carrera["ambiente"][:4]:
            u = f"{fila['u']:.9f}"
            self.assertIn(u, generador)
            linea = next(l for l in salida.splitlines() if u in l)
            self.assertEqual(int(linea.split()[2]), fila["graves"] + fila["leves"])

    def test_piloto_afectado_y_transiciones(self):
        self.assertIn("= 1  ->  ALO", ejecutar("sorteos"))
        self.assertIn("Un choque interrumpió", ejecutar("markov", "--piloto", "ALO"))
        salida = ejecutar("markov")
        for paso in self.carrera["markov"]["PER"]["pasos"]:
            linea = next(l for l in salida.splitlines() if f"{paso['u']:.9f}" in l)
            self.assertEqual(
                linea.split()[-1], "RETIRADO" if paso["destino"] else "OPERATIVO"
            )

    def test_ritmo_y_clasificacion(self):
        ritmo = ejecutar("ritmo_seco")
        competicion = ejecutar("competicion")
        for c in self.carrera["cruces"]:
            if c["piloto"] == "LEC" and c["vuelta"] == 2:
                self.assertIn(f"{c['parcial_ms']/1000:.3f}", ritmo)
        self.assertIn(f"{len(self.carrera['cruces'])} cruces", competicion)
        for piloto, registro in self.carrera["resultado"].items():
            fila = next(
                l
                for l in competicion.splitlines()
                if f"{registro['pista_ms']/1000:.3f}" in l
            )
            self.assertEqual(fila.split()[1], piloto)

    def test_api_cruce_y_avisos(self):
        import json

        salida = ejecutar("api")
        self.assertIn(
            json.dumps(self.carrera["cruces"][0], indent=2, ensure_ascii=False), salida
        )
        for evento in self.carrera["avisos"][:2]:
            self.assertIn(evento["titulo"], salida)
            self.assertIn(f"{evento['reloj_ms']/64000:.2f} s", salida)

    def test_recorrido_completo_y_pausas(self):
        completo = ejecutar("exposicion", "--todo")
        self.assertEqual(completo.count("De / a"), 20)
        with (
            patch.object(sys, "argv", ["exposicion.py"]),
            patch.object(sys.stdin, "isatty", return_value=True),
            patch("builtins.input", return_value="") as avanzar,
            redirect_stdout(StringIO()) as terminal,
        ):
            exposicion.main()
        self.assertEqual(avanzar.call_count, 9)
        self.assertEqual(terminal.getvalue().count("De / a"), 1)
        self.assertIn("Clasificación |", terminal.getvalue())
