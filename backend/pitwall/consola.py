"""Importaciones y argumentos para ejecutar cada archivo desde el editor."""

import argparse
from pathlib import Path
import sys


def paquete():
    """Permite ejecutar un archivo del paquete con el botón de ejecutar del editor."""
    carpeta = Path(__file__).resolve().parent
    sys.path.insert(0, str(carpeta.parent))
    return carpeta.name


def piloto_elegido(predeterminado=None):
    from .fiabilidad import PILOTOS_F1DB

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--piloto",
        type=str.upper,
        choices=sorted(PILOTOS_F1DB),
        default=predeterminado,
        help="Código de tres letras, por ejemplo PER",
    )
    return parser.parse_args().piloto
