import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";
import { Object3D } from "three";
import {
  leerRutas,
  situar,
  situarParrilla,
  type Cruce,
} from "../app/monza/trayectorias";

function rutasDelModelo() {
  const b = readFileSync(
    path.resolve(__dirname, "../public/models/monza_2024.glb"),
  );
  const d = JSON.parse(b.toString("utf8", 20, 20 + b.readUInt32LE(12)));
  const root = new Object3D();
  for (const n of d.nodes) {
    const o = new Object3D();
    o.name = n.name ?? "";
    o.userData = n.extras ?? {};
    if (n.translation) o.position.fromArray(n.translation);
    root.add(o);
  }
  return leerRutas(root);
}

test("el derrape respeta el instante del suceso y los cruces", () => {
  const rutas = rutasDelModelo(),
    parrilla = [{ piloto: "LEC", cajon: 4, dorsal: 16, equipo: "Ferrari" }];
  const pasos = new Map<string, Cruce[]>([
    [
      "LEC",
      [
        {
          piloto: "LEC",
          vuelta: 1,
          sector: 1,
          compuesto: "MEDIUM",
          contexto: "pista",
          estado: "en_carrera",
          carril_ms: 0,
          reloj_ms: 32000,
          parcial_ms: 32000,
        },
      ],
    ],
  ]);
  for (const t of [9999, 11200, 15001]) {
    const normal = situarParrilla(rutas, parrilla, pasos, t)[0]!;
    const conImpacto = situarParrilla(rutas, parrilla, pasos, t, [
      { piloto: "LEC", reloj_ms: 10000 },
    ])[0]!;
    expect(conImpacto.progreso).toBe(normal.progreso);
    expect(conImpacto.p.distanceTo(normal.p) > 1).toBe(t === 11200);
  }
});

test("la ruta pasa por el box asignado y respeta los dos relojes de sector", () => {
  const r = rutasDelModelo();
  expect(new Set(Object.values(r.boxes)).size).toBe(10);
  const p = {
    piloto: "LEC",
    compuesto: "MEDIUM",
    estado: "en_carrera",
    sector: 3,
    vuelta: 15,
    contexto: "entrada_pits",
    parcial_ms: 30000,
    reloj_ms: 30000,
    carril_ms: 25000,
    servicio_ms: 2500,
    cola_ms: 1000,
  };
  const pasos: Cruce[] = [
    p,
    {
      ...p,
      contexto: "salida_pits",
      vuelta: 16,
      sector: 1,
      parcial_ms: 45000,
      reloj_ms: 75000,
      carril_ms: 0,
    },
  ];
  const muestra = (ms: number) => situar(r, pasos, ms, 4, "Ferrari")!;
  const sec = muestra(30000);
  expect(muestra(0).enCarril).toBe(false);
  expect(sec.enCarril).toBe(true);
  expect(muestra(75000).enCarril).toBe(false);
  expect(sec.p.distanceTo(r.pits.posicion(r.meta).p)).toBeLessThan(0.001);
  expect(muestra(30001).p.distanceTo(sec.p)).toBeLessThan(1);
  expect(
    muestra(75000).p.distanceTo(r.sectores[0].puntos.at(-1)!),
  ).toBeLessThan(0.001);
  const quietos = [],
    colas = [];
  for (let t = 0; t < 75000; t += 100) {
    const a = muestra(t);
    if (a.enBox) quietos.push(a.p);
    if (a.enCola) colas.push(a.p);
  }
  expect(quietos.length).toBe(25);
  expect(colas.length).toBe(10);
  expect(quietos[0].distanceTo(quietos.at(-1)!)).toBeLessThan(0.001);
  expect(colas[0].distanceTo(quietos[0])).toBeGreaterThan(6);
  expect(muestra(75001)).toBeNull();
});

test("los veinte coches parten de sus cajones y giran sin saltos al cambiar de vuelta", async ({
  request,
}) => {
  const r = rutasDelModelo(),
    respuesta = await request.post("/api/iniciar-monza", {
      data: { semilla: 949531 },
    }),
    carrera = await respuesta.json();
  const pilotos = await (await request.get("/api/coches-monza")).json();
  const pasos = new Map<string, Cruce[]>(
    pilotos.map((f: { piloto: string }) => [
      f.piloto,
      carrera.cruces.filter((c: Cruce) => c.piloto === f.piloto),
    ]),
  );
  const poses = (t: number) => situarParrilla(r, pilotos, pasos, t);
  const parrilla = poses(0),
    salida = poses(2500);
  expect(parrilla.filter(Boolean)).toHaveLength(20);
  for (let i = 0; i < 20; i++)
    expect(parrilla[i]!.p.distanceTo(salida[i]!.p)).toBeGreaterThan(3);
  const lec = pasos.get("LEC")!,
    llegada = lec.find((p) => p.vuelta === 3 && p.sector === 3)!.reloj_ms;
  const antes = situar(r, lec, llegada - 1, 4, "Ferrari")!,
    despues = situar(r, lec, llegada + 1, 4, "Ferrari")!;
  expect(antes.p.distanceTo(despues.p)).toBeLessThan(0.4);
  expect(antes.direccion.angleTo(despues.direccion)).toBeLessThan(0.01);
  expect(despues.distancia - antes.distancia).toBeGreaterThan(0);
  expect(despues.distancia - antes.distancia).toBeLessThan(0.4);
  const perfil = r.perfiles[0]!;
  expect(perfil.at(-1)).toBe(1);
  expect(
    Math.max(...perfil.slice(1).map((x, i) => x - perfil[i])),
  ).toBeGreaterThan(
    2 * Math.min(...perfil.slice(1).map((x, i) => x - perfil[i])),
  );
});
