"""Paso 5. Consultar las transiciones mecánicas que aplicó el motor."""

if __name__ == "__main__" and not __package__:
    from consola import paquete

    __package__ = paquete()

from .consola import ejemplo, piloto_elegido
from .procesos import Estado


def mostrar(piloto="PER"):
    carrera, _ = ejemplo()
    registro = carrera["markov"][piloto]
    umbral, riesgo = registro["matriz"][Estado.OPERATIVO]
    pasos = registro["pasos"]
    print(f"5. Markov | {piloto} | Semilla {carrera['semilla']}")
    print(f"Riesgo por vuelta propia = {riesgo:.7%}. Si U < {umbral:.9f}, continúa.")
    print(" Vuelta   Reloj (s)      U            Origen        Destino")
    for f in pasos:
        antes = Estado(f["origen"]).name
        despues = Estado(f["destino"]).name
        print(
            f"{f['vuelta']:5}    {f['reloj_ms']/1000:9.3f}    {f['u']:.9f}    "
            f"{antes:12}  {despues}"
        )
    causa = carrera["resultado"][piloto]["causa_retiro"]
    if causa == "accidente":
        print("Un choque interrumpió la cadena. No se cuenta como avería.")
    elif causa == "averia_mecanica":
        print("Avería. RETIRADO es absorbente. El motor deja de programar sectores.")
    else:
        print("El coche llegó a meta sin avería.")
    print(
        f"Sin choques, probabilidad de seguir operativo tras {len(pasos)} pasos "
        f"= (1-p)^{len(pasos)} = {umbral**len(pasos):.6%}."
    )


if __name__ == "__main__":
    mostrar(piloto_elegido("PER"))
