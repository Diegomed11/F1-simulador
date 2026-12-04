import { MathUtils, PerspectiveCamera, Vector3 } from "three";
import type { leerRutas } from "./trayectorias";

// Inicio de la toma y emplazamiento del objetivo, en metros desde la línea de su sector.
// Lateral positivo a la derecha de la marcha. Las grúas de las variantes cubren entrada y salida.
const puestos: [number, number, number, number][][] = [
  [
    [0, 175, 10, 6],
    [255, 560, -12, 7.5],
    [675, 1006, 19, 8],
    [1019, 1110, -13, 4.6],
    [1240, 1490, 15, 6.3],
    [1610, 1820, 11, 5.5],
  ],
  [
    [0, 278, -13, 6.7],
    [324, 438, 19, 7.4],
    [551, 760, -18, 6.5],
    [822, 1015, 16, 7.1],
    [1080, 1340, -12, 5],
    [1406, 1548, -12, 4.4],
    [1620, 1750, 11, 4.8],
  ],
  [
    [0, 228, 21, 8.5],
    [276, 379, -14, 5.8],
    [497, 832, -12, 6.7],
    [923, 1230, 12, 6.1],
    [1365, 1585, 19, 9],
    [1680, 1850, -11, 6.1],
  ],
];

export function camarasPista(rutas: ReturnType<typeof leerRutas>) {
  function pedestal(
    via: typeof rutas.pits,
    m: number,
    lateral: number,
    alto: number,
    avance = 0,
  ) {
    const { p, direccion } = via.posicion(m);
    p.addScaledVector(direccion, avance);
    p.x -= direccion.z * lateral;
    p.z += direccion.x * lateral;
    p.y += alto;
    return p;
  }
  const circuito = puestos.map((tomas, sector) =>
    tomas.map(([desde, sitio, lateral, alto]) => ({
      desde,
      posicion: pedestal(rutas.sectores[sector], sitio, lateral, alto),
    })),
  );
  const garajes = new Map(
    Object.entries(rutas.boxes).map(([equipo, m]) => [
      equipo,
      {
        centro: rutas.pits.posicion(m).p,
        posicion: pedestal(rutas.pits, m, -6, 2.2, 5),
      },
    ]),
  );
  const objetivo = new Vector3(),
    mirada = new Vector3();
  let anterior: Vector3 | undefined;
  return (
    camera: PerspectiveCamera,
    sector: number,
    p: Vector3,
    direccion: Vector3,
    equipo: string,
    enCarril: boolean,
    delta: number,
  ) => {
    const plaza = garajes.get(equipo);
    const enBox = !!(
      plaza &&
      enCarril &&
      plaza.centro.distanceToSquared(p) < 8100
    );
    let posicion;
    if (enBox && plaza) posicion = plaza.posicion;
    else {
      const metros = rutas.sectores[sector].cercano(p);
      const tomas = circuito[sector];
      const toma = tomas.findLast((t) => t.desde <= metros) ?? tomas[0];
      posicion = toma.posicion;
    }
    camera.position.copy(posicion);
    const distancia = Math.max(3, posicion.distanceTo(p));
    objetivo
      .copy(p)
      .addScaledVector(direccion, enBox ? 0 : Math.min(2.4, distancia * 0.012));
    objetivo.y += enBox ? 0.65 : 0.8;
    const lente = enBox
      ? MathUtils.clamp(80 / Math.sqrt(distancia), 10, 47)
      : MathUtils.clamp(
          2 *
            MathUtils.radToDeg(
              Math.atan((6.5 + 0.038 * distancia) / distancia),
            ),
          6.5,
          48,
        );
    if (posicion !== anterior || delta < 0 || delta > 0.3) {
      mirada.copy(objetivo);
      camera.fov = lente;
    } else if (delta > 0) {
      mirada.lerp(objetivo, 1 - Math.exp(-delta / 0.043));
      camera.fov = MathUtils.lerp(
        camera.fov,
        lente,
        1 - Math.exp(-delta / 0.22),
      );
    }
    camera.lookAt(mirada);
    anterior = posicion;
  };
}
