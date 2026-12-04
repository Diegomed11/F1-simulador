import { expect, test } from "@playwright/test";

test("sólo la salida sortea la carrera y una orden tras la lluvia mantiene el reloj", async ({
  page,
}) => {
  let inicios = 0;
  await page.route("**/api/iniciar-monza", async (route) => {
    inicios++;
    const response = await route.fetch({
      postData: { ...route.request().postDataJSON(), semilla: 42 },
    });
    await route.fulfill({ response });
  });
  await page.goto("/");
  await expect(page.locator(".torre li")).toHaveCount(20);
  await expect(page.getByLabel("Cámara")).toHaveValue("mapa");
  const salida = page.getByRole("button", { name: "Iniciar carrera" });
  await expect(salida).toBeEnabled();
  expect(inicios).toBe(0);
  await expect(page.locator(".televisor time")).toHaveText("0:00.000");
  await expect(page.getByText("Empieza a llover")).toHaveCount(0);
  await page.clock.install();
  await salida.click();
  const pausa = page.getByRole("button", { name: "Pausar", exact: true });
  await expect(pausa).toBeVisible();
  await page.clock.fastForward(90000);
  await expect(page.locator(".orden-radio")).toContainText("Empieza a llover");
  await pausa.click();
  const t = await page.locator(".televisor time").textContent();
  await page.getByLabel("Orden de boxes").selectOption("INTERMEDIATE");
  await page.getByRole("button", { name: "Enviar orden" }).click();
  await expect(page.locator(".orden-radio")).toContainText(
    "Orden confirmada para LEC",
  );
  await expect(page.locator(".plan-radio")).toContainText("V2 · Intermedios");
  await expect(page.locator(".televisor time")).toHaveText(t!);
  expect(inicios).toBe(1);
});

test("la vista móvil sin WebGL conserva el circuito y los veinte coches animados", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(() => {
    const get = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (
      this: HTMLCanvasElement,
      tipo: string,
      ...opciones: unknown[]
    ) {
      return tipo.includes("webgl")
        ? null
        : Reflect.apply(get, this, [tipo, ...opciones]);
    } as typeof get;
  });
  await page.goto("/monza/carrera");
  const salida = page.getByRole("button", { name: "Iniciar carrera" });
  await expect(salida).toBeEnabled();
  await expect(page.getByLabel("Cámara")).toBeDisabled();
  const bitmap = () =>
    page
      .locator(".cine canvas")
      .evaluate((e) => (e as HTMLCanvasElement).toDataURL());
  const antes = await bitmap();
  await salida.click();
  await expect(page.locator(".televisor time")).not.toHaveText("0:00.000");
  await expect.poll(async () => (await bitmap()) !== antes).toBe(true);
  await expect(page.locator(".torre li")).toHaveCount(20);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
});
