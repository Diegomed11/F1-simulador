import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";
import { Object3D } from "three";
import { leerRutas, situar, type Cruce } from "../app/monza/trayectorias";

test("la ruta pasa por el box asignado y respeta los dos relojes de sector", () => {
  const b = readFileSync(
    path.resolve(__dirname, "../public/models/monza_2024.glb"),
  );
  const d = JSON.parse(b.toString("utf8", 20, 20 + b.readUInt32LE(12)));
  const root = new Object3D();
  for (const n of d.nodes) {
    const o = new Object3D();
    o.name = n.name;
    o.userData = n.extras ?? {};
    if (n.translation) o.position.fromArray(n.translation);
    root.add(o);
  }
  const r = leerRutas(root);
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

test("el muro permite reproducir, dirigir un equipo y comparar dos políticas", async ({
  page,
  request,
}) => {
  await page.goto("/monza/carrera");
  await expect(
    page.getByRole("heading", { name: "Carrera en 3D" }),
  ).toBeVisible();
  const visor = page.locator(".repeticion");
  await visor.getByRole("button", { name: "Reproducir", exact: true }).click();
  await expect(visor.locator("time")).not.toHaveText("0:00.000");
  await visor.getByRole("button", { name: "Pausar", exact: true }).click();
  const pausado = await visor.locator("time").textContent();
  await visor.getByRole("combobox", { name: /Velocidad/ }).selectOption("16");
  await expect(visor.locator("time")).toHaveText(pausado!);
  await visor.getByRole("button", { name: /próxima parada/ }).click();
  await expect(visor.locator(".televisor")).toContainText("V15");
  await page.getByLabel("Dirigir", { exact: true }).selectOption("equipo");
  await expect(page.getByLabel(/Orden para/).first()).toBeVisible();
  await page.getByLabel(/Futuros emparejados/).fill("2");
  await page
    .getByRole("button", { name: "Comparar A y B", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Comparación de estrategias" }),
  ).toBeVisible();
  await expect(page.getByText(/2 futuros/)).toBeVisible();
  await page.getByText("Ver grafo RDF de esta decisión").click();
  await expect(page.locator("pre.grafo")).toContainText("usaJuego");
  expect(
    (
      await request.post("/api/gran-premio", { data: { piloto: "XXX" } })
    ).status(),
  ).toBe(422);
  expect(
    (
      await request.post("/api/gran-premio", {
        data: { a: { ordenes: [{ vuelta: 54, compuesto: "HARD" }] } },
      })
    ).status(),
  ).toBe(422);
});
