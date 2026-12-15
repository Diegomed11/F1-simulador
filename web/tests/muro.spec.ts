import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import type { Telemetria } from "../app/pitwall";

const repo = path.resolve(__dirname, "../..");
const informe = JSON.parse(
  readFileSync(
    path.join(repo, "ejemplos/montecarlo_v18_v20/resumen.json"),
    "utf8",
  ),
);
const api = "http://127.0.0.1:8103/api";
const python = path.join(
  repo,
  process.platform === "win32"
    ? ".venv/Scripts/python.exe"
    : ".venv/bin/python",
);

test("FastAPI reproduce el resumen completo y Next muestra el cálculo solicitado", async ({
  request,
  page,
}) => {
  const respuesta = await request.get(api + "/referencia");
  expect(respuesta.ok()).toBeTruthy();
  const ref: Telemetria = await respuesta.json();
  expect(ref.estado).toEqual(informe.punto.estado);
  expect(ref.historial.map((v) => v.numero)).toEqual(
    Array.from({ length: 17 }, (_, i) => i + 1),
  );
  const consulta = {
    carrera: ref.carrera,
    parada_a: 18,
    parada_b: 20,
    repeticiones: 5000,
    semilla_mc: 2026,
  };
  const directa = await request.post(api + "/comparaciones", {
    data: consulta,
  });
  expect(directa.ok()).toBeTruthy();
  expect(await directa.json()).toEqual(informe.resumen);

  await page.goto("/archivo/laboratorio");
  await expect(
    page.getByRole("button", { name: "Entrar a pits en la 18" }),
  ).toBeVisible();
  const calculo = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/comparaciones") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Comparar paradas" }).click();
  const proxied = await calculo;
  expect(proxied.request().postDataJSON()).toEqual(consulta);
  expect(await proxied.json()).toEqual(informe.resumen);
  const resultado = page.locator(".resultado");
  await expect(resultado).toContainText("-5.739 s");
  await expect(resultado).toContainText("4,069");
  await expect(resultado).toContainText("931");
  await page.getByLabel("Parada B", { exact: true }).fill("18");
  await expect(resultado).toHaveCount(0);
  await page.getByLabel("Futuros", { exact: true }).fill("20");
  await page.getByRole("button", { name: "Comparar paradas" }).click();
  await expect(resultado).toContainText("Empates · 20");
});

test("una parada desde el navegador reproduce las vueltas del motor y sobrevive a recargar", async ({
  page,
}) => {
  const referencia = JSON.parse(
    execFileSync(
      python,
      [
        "-c",
        [
          "import json",
          "from dataclasses import asdict",
          "from backend.pitwall.simulacion import *",
          "print(json.dumps([asdict(v) for v in simular_carrera(Configuracion(), {18: Compuesto.INTERMEDIO},42)[17:19]]))",
        ].join("\n"),
      ],
      { cwd: repo, encoding: "utf8" },
    ),
  );
  await page.goto("/archivo/laboratorio");
  const respuesta = page.waitForResponse((r) =>
    r.url().endsWith("/api/vueltas"),
  );
  await page.getByRole("button", { name: "Entrar a pits en la 18" }).click();
  const paso: Telemetria = await (await respuesta).json();
  expect(paso.historial.at(-1)).toEqual(referencia[0]);
  expect(paso.estado).toMatchObject({
    vuelta: 19,
    edad: 0,
    compuesto: "intermedio",
    paradas_previas: 1,
  });
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Entrar a pits en la 19" }),
  ).toBeVisible();
  const segundo = page.waitForResponse((r) => r.url().endsWith("/api/vueltas"));
  await page.getByRole("button", { name: "Seguir en pista" }).click();
  const siguiente: Telemetria = await (await segundo).json();
  expect(siguiente.historial.at(-1)).toEqual(referencia[1]);
  expect(siguiente.estado?.vuelta).toBe(20);
});

test("en móvil se configura una carrera, se llega a meta y se recupera la referencia", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/archivo/laboratorio");
  await page.getByRole("button", { name: "Configurar carrera" }).click();
  await page.getByLabel("Vueltas de carrera").fill("2");
  await page.getByLabel("Pista inicial").selectOption("mojada");
  await page.getByRole("button", { name: "Comenzar desde la salida" }).click();
  await expect(page.locator(".lecturas")).toContainText("Mojada");
  await page.getByRole("button", { name: "Seguir en pista" }).click();
  await page.getByRole("button", { name: "Entrar a pits en la 2" }).click();
  await expect(page.getByText("Bandera a cuadros")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Comparar paradas" }),
  ).toBeDisabled();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.getByRole("button", { name: "Configurar carrera" }).click();
  await page
    .getByRole("button", { name: "Cargar vuelta 18 de referencia" })
    .click();
  await expect(
    page.getByRole("button", { name: "Entrar a pits en la 18" }),
  ).toBeVisible();
});

test("la API rechaza paradas pasadas, trabajo fuera de rango y decisiones después de meta", async ({
  request,
}) => {
  const ref = await (await request.get(api + "/referencia")).json();
  for (const variante of [
    { parada_a: 17 },
    { parada_b: 31 },
    { repeticiones: 1 },
    { repeticiones: 10001 },
  ]) {
    const data = {
      carrera: ref.carrera,
      parada_a: 18,
      parada_b: 20,
      repeticiones: 2,
      ...variante,
    };
    expect(
      (await request.post(api + "/comparaciones", { data })).status(),
    ).toBe(422);
  }
  const data = { carrera: { vueltas: 1, decisiones: [null] }, montar: "seco" };
  expect((await request.post(api + "/vueltas", { data })).status()).toBe(409);
  expect(
    (
      await request.post(api + "/carreras", {
        data: { vueltas: 1, decisiones: [null, null] },
      })
    ).status(),
  ).toBe(422);
});
