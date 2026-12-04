import { expect, test } from "@playwright/test";

test("Monza conserva los parciales reales y recalcula las dos estrategias", async ({ page, request }) => {
  const modelo = await request.get("/models/monza_2024.glb");
  const bytes = await modelo.body();
  expect(bytes.toString("ascii", 0, 4)).toBe("glTF");
  const gltf = JSON.parse(bytes.toString("utf8", 20, 20 + bytes.readUInt32LE(12)));
  const ruta = (nombre: string): number[] => gltf.nodes.find((n: { name: string }) => n.name === nombre).extras.puntos_gltf;
  const tramos = [1, 2, 3].map(i => ruta("Ruta_S" + i));
  let longitud = 0;
  for (const [i, tramo] of tramos.entries()) {
    expect(tramo.slice(-3)).toEqual(tramos[(i + 1) % 3].slice(0, 3));
    for (let j = 3; j < tramo.length; j += 3)
      longitud += Math.hypot(tramo[j]-tramo[j-3], tramo[j+1]-tramo[j-2], tramo[j+2]-tramo[j-1]);
  }
  expect(longitud).toBeCloseTo(5793, 1);
  const contiene = (tramo: number[], p: number[]) => tramo.some((_, i) =>
    i % 3 === 0 && p.every((v, k) => tramo[i+k] === v));
  expect(contiene(tramos[2], ruta("Ruta_Pits").slice(0,3))).toBeTruthy();
  expect(contiene(tramos[0], ruta("Ruta_Pits").slice(-3))).toBeTruthy();
  expect((await request.post("/api/monza", {data:{una:15, primera:38, segunda:16}})).status()).toBe(422);
  await page.goto("/");
  await page.getByRole("link", { name: "Monza 2024" }).click();
  await expect(page.getByText("-7.305 s")).toBeVisible();
  await expect(page.locator(".vista-monza canvas").or(page.getByText(/requiere WebGL/))).toBeVisible();
  await expect(page.getByRole("cell", {name:"27.361", exact:true})).toBeVisible();
  await page.getByRole("slider").fill("52");
  await expect(page.getByText("Sin registro")).toBeVisible();
  await page.getByLabel("Plan B · segunda parada").fill("30");
  await page.getByRole("button", {name:"Comparar estrategias"}).click();
  await expect(page.getByText(/B \(16, 30\)/)).toBeVisible();
  await expect(page.getByText("-7.305 s")).toHaveCount(0);
});

test("el reloj distingue un ciclo de pits de una inversión en pista", async ({ page }) => {
  await page.goto("/monza");
  await page.getByRole("link", { name: "Reloj de parrilla" }).click();
  await page.getByRole("combobox", { name: /Reloj/ }).selectOption("observado");
  await expect(page.getByText("Ciclo de pits · PER quedó por delante de VER")).toBeVisible();
  await page.getByRole("slider", {name:/Vuelta/}).fill("4");
  await expect(page.getByText("En pista · OCO quedó por delante de TSU")).toBeVisible();
  await page.getByRole("combobox", { name: /Reloj/ }).selectOption("simulado");
  await page.getByRole("slider", {name:/Vuelta/}).fill("159");
  const orden = page.getByRole("table").first().getByRole("row");
  await expect(orden.nth(1)).toContainText("NOR");
  await expect(page.getByText("Retirado · 7 v. completadas").first()).toBeVisible();
});

test("cada coche tiene su tasa y deja de registrar sectores al retirarse", async ({ page, request }) => {
  await page.goto("/monza/parrilla");
  const tasa = page.getByRole("combobox", { name: /Tasa de abandono/ });
  await expect(tasa).toHaveValue("coches");
  await expect(page.getByRole("combobox", { name: /Reloj/ })).toHaveValue("simulado");
  const api = await (await request.get("/api/parrilla")).json();
  expect(api.fiabilidad).toBe("coches");
  await expect(page.getByText("Avería · V36", { exact: true })).toBeVisible();
  const leclerc = page.getByRole("table").last().getByRole("row").filter({ has: page.getByRole("rowheader", { name: "LEC", exact: true }) });
  const sainz = page.getByRole("table").last().getByRole("row").filter({ has: page.getByRole("rowheader", { name: "SAI", exact: true }) });
  await expect(leclerc).toContainText("0.0700 %");
  await expect(sainz).toContainText("0.0404 %");
  await expect(page.getByText("Debut · referencia del equipo")).toBeVisible();
  await expect(leclerc.getByRole("cell").last()).toHaveText("P3");
  await page.getByRole("slider", {name:/Vuelta/}).fill("105");
  await expect(page.getByRole("table").first().getByText("LEC", { exact: true })).toBeVisible();
  await page.getByRole("slider", {name:/Vuelta/}).fill("106");
  await expect(page.getByRole("table").first().getByText("LEC", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("table").first().getByText("SAI", { exact: true })).toBeVisible();
  await tasa.selectOption("equipos");
  await page.getByRole("button", { name: "Aplicar al reloj simulado" }).click();
  await expect(sainz).toContainText("0.0560 %");
  await expect(leclerc).toContainText("0.0560 %");
  await tasa.selectOption("sin_fallas");
  await page.getByRole("button", { name: "Aplicar al reloj simulado" }).click();
  await expect(page.getByText(/Averías mecánicas en esta corrida: 0/)).toBeVisible();
  await expect(page.getByRole("table").first().getByText("LEC", { exact: true })).toBeVisible();
  expect((await request.get("/api/parrilla?fiabilidad=invalida")).status()).toBe(422);
  expect((await request.get("/api/parrilla?semilla=-1")).status()).toBe(422);
});
