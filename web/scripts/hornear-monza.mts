// Muestrea el mismo movimiento del visor para las curvas de animación de Blender.
import { readFileSync, writeFileSync } from "node:fs";
import { Object3D } from "three";
import {
  leerRutas,
  situarParrilla,
  colorRueda,
  type Cruce,
  type Inscrito,
} from "../app/monza/trayectorias.ts";

const [fuente, archivo] = process.argv.slice(2);
const carrera = JSON.parse(readFileSync(fuente, "utf8")) as {
  inscritos: Inscrito[];
  cruces: Cruce[];
  incidentes_graves?: { piloto: string; reloj_ms: number }[];
};
const bytes = readFileSync(
  new URL("../public/models/monza_2024.glb", import.meta.url),
);
const gltf = JSON.parse(
  bytes.toString("utf8", 20, 20 + bytes.readUInt32LE(12)),
);
const raiz = new Object3D();
for (const n of gltf.nodes) {
  const o = new Object3D();
  o.name = n.name ?? "";
  o.userData = n.extras ?? {};
  if (n.translation) o.position.fromArray(n.translation);
  raiz.add(o);
}
const rutas = leerRutas(raiz),
  pasos = new Map<string, Cruce[]>(),
  fin = carrera.cruces.at(-1)!.reloj_ms;
const tiempos = new Set<number>([0, fin]);
const anclas = new Map<string, Set<number>>();
for (const f of carrera.inscritos) {
  pasos.set(f.piloto, []);
  anclas.set(f.piloto, new Set([0]));
}
for (const c of carrera.cruces) {
  pasos.get(c.piloto)!.push(c);
  tiempos.add(c.reloj_ms);
  anclas.get(c.piloto)!.add(c.reloj_ms);
}
for (let t = 0; t < fin; t += 125) tiempos.add(t);
const servicios = new Map(
  carrera.inscritos.map((f) => [f.piloto, new Map<number, number>()]),
);
const cambiosGoma = new Map(
  carrera.inscritos.map((f) => [f.piloto, [] as [number, string][]]),
);
const curvas = new Map(
  carrera.inscritos.map((f) => [f.piloto, [] as number[][]]),
);
for (const t of [...tiempos].sort((a, b) => a - b)) {
  situarParrilla(
    rutas,
    carrera.inscritos,
    pasos,
    t,
    carrera.incidentes_graves,
  ).forEach((pose, i) => {
    if (!pose) return;
    const fila = curvas.get(carrera.inscritos[i].piloto)!,
      prev = fila.at(-1);
    let ang = Math.atan2(-pose.direccion.x, -pose.direccion.z);
    if (prev)
      ang =
        prev[4] + Math.atan2(Math.sin(ang - prev[4]), Math.cos(ang - prev[4]));
    const x = pose.p.x,
      y = -pose.p.z,
      z = pose.p.y;
    const metros = prev
      ? prev[5] + Math.hypot(x - prev[1], y - prev[2], z - prev[3])
      : 0;
    fila.push([t, x, y, z, ang, metros, pose.giro]);
    const piloto = carrera.inscritos[i].piloto;
    if (pose.enBox)
      servicios.get(piloto)!.set(pose.servicioInicio, pose.servicioFin);
    const cambios = cambiosGoma.get(piloto)!,
      goma = colorRueda(pasos.get(piloto)!, pose, t);
    if (cambios.at(-1)?.[1] !== goma) cambios.push([t, goma]);
  });
}
function reducir(
  tramo: number[][],
  a: number,
  b: number,
  resultado: number[][],
) {
  if (b <= a) return;
  let mayor = 1,
    indice = -1;
  for (let i = a + 1; i < b; i++) {
    const f = (tramo[i][0] - tramo[a][0]) / (tramo[b][0] - tramo[a][0]);
    const error = (j: number) =>
      Math.abs(tramo[i][j] - tramo[a][j] - (tramo[b][j] - tramo[a][j]) * f);
    const valor = Math.max(
      error(1) / 0.12,
      error(2) / 0.12,
      error(4) / 0.035,
      error(5) / 0.15,
      error(6) / 0.025,
    );
    if (valor > mayor) {
      mayor = valor;
      indice = i;
    }
  }
  if (indice >= 0) {
    reducir(tramo, a, indice, resultado);
    reducir(tramo, indice, b, resultado);
  } else resultado.push(tramo[b]);
}
const coches = carrera.inscritos.map((f) => {
  const muestras = curvas.get(f.piloto)!,
    claves = muestras.length ? [muestras[0]] : [];
  let prev = 0;
  for (let i = 1; i < muestras.length; i++)
    if (
      anclas.get(f.piloto)!.has(muestras[i][0]) ||
      i === muestras.length - 1
    ) {
      reducir(muestras, prev, i, claves);
      prev = i;
    }
  return {
    ...f,
    claves: claves.map((a) => a.map((v) => Math.round(10000 * v) / 10000)),
    gomas: cambiosGoma.get(f.piloto),
    servicios: [...servicios.get(f.piloto)!.entries()],
  };
});
writeFileSync(archivo, JSON.stringify({ fin, coches }));
