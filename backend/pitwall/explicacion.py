from rdflib import Graph, Literal, Namespace, RDF

from .ritmo_seco import DATOS

PW = Namespace("https://pitwall.local/ontologia#")


def explicar(d):
    g = Graph().parse(DATOS / "pitwall.ttl")
    p = d["piloto"]
    auto = PW["auto-" + p]
    piloto = PW["piloto-" + p]
    v = PW[f"{p}-vuelta-{d['vuelta']}"]
    juego = PW[f"{p}-juego-{d['juego']}"]
    superficie = PW[d["superficie"]]
    compuesto = PW[d["compuesto"]]
    for s, pred, o in [
        (piloto, RDF.type, PW.Piloto),
        (auto, RDF.type, PW.Auto),
        (piloto, PW.conduce, auto),
        (v, RDF.type, PW.Vuelta),
        (v, PW.auto, auto),
        (v, PW.usaJuego, juego),
        (v, PW.superficie, superficie),
        (juego, RDF.type, PW.JuegoDeNeumaticos),
        (juego, PW.tieneCompuesto, compuesto),
        (v, PW.edad, Literal(d["edad"])),
        (v, PW.instanteMs, Literal(d["reloj_ms"])),
        (v, PW.costeSeguir, Literal(d["seguir_s"])),
        (v, PW.costeParar, Literal(d["parar_s"])),
        (auto, PW.riesgoPorVuelta, Literal(d["riesgo_por_vuelta"])),
        (v, PW.puestoEnLinea, Literal(d["puesto_en_linea"])),
        (v, PW.razon, Literal(d["motivo"])),
    ]:
        g.add((s, pred, o))
    if d["delante"]:
        g.add((v, PW.delante, PW["auto-" + d["delante"]]))
        g.add((v, PW.brechaS, Literal(d["gap_s"])))
    if d["montar"]:
        parada = PW[f"{p}-parada-v{d['vuelta']}"]
        g.add((parada, RDF.type, PW.Parada))
        g.add((v, PW.ordena, parada))
        g.add((parada, PW.monta, PW[d["montar"]]))
    consulta = """SELECT ?goma WHERE { ?v pw:superficie ?estado . ?goma pw:adecuadoPara ?estado } ORDER BY ?goma"""
    compatibles = [
        str(r.goma).split("#")[-1]
        for r in g.query(consulta, initBindings={"v": v}, initNs={"pw": PW})
    ]
    return dict(
        observado=d,
        compatibles=compatibles,
        compatible=d["compuesto"] in compatibles,
        turtle=g.serialize(format="turtle").rstrip() + "\n",
    )
