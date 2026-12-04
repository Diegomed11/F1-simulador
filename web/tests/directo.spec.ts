import { expect, test } from "@playwright/test";

test("el primer fotograma de salida y reanudación conserva un reloj positivo", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const solicitar = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (cb) => solicitar((t) => cb(t - 55));
  });
  await page.goto("/");
  await page.waitForSelector(".televisor time");
  await page.evaluate(() => {
    const nodo = document.querySelector(".televisor time")!;
    new MutationObserver(() => {
      if (nodo.textContent?.includes("-"))
        nodo.setAttribute("data-negativo", nodo.textContent);
    }).observe(nodo, { subtree: true, characterData: true, childList: true });
  });
  await page.getByRole("button", { name: "Iniciar carrera" }).click();
  const tiempo = page.locator(".televisor time");
  const pausa = page.getByRole("button", { name: "Pausar", exact: true });
  await expect(pausa).toBeVisible({ timeout: 30000 });
  await expect(tiempo).not.toHaveText("0:00.000");
  await pausa.click();
  const marca = await tiempo.textContent();
  await page.getByRole("button", { name: "Continuar carrera" }).click();
  await expect(tiempo).not.toHaveText(marca!);
  await expect(tiempo).not.toHaveAttribute("data-negativo", /./);
});

test("la torre en meta distingue NC y muestra las brechas del resultado simulado", async ({
  page,
}) => {
  await page.route("**/api/iniciar-monza", async (ruta) => {
    const respuesta = await ruta.fetch({
      postData: { ...ruta.request().postDataJSON(), semilla: 15 },
    });
    await ruta.fulfill({ response: respuesta });
  });
  await page.goto("/");
  await expect(page.locator(".torre li")).toHaveCount(20);
  await page.clock.install();
  const inicio = page.waitForResponse((r) =>
    r.url().endsWith("/api/iniciar-monza"),
  );
  await page.getByRole("button", { name: "Iniciar carrera" }).click();
  const carrera = (await (await inicio).json()) as {
    cruces: { reloj_ms: number }[];
    resultado: Record<
      string,
      {
        puesto: number | null;
        vueltas_perdidas: number;
        brecha_ms: number | null;
      }
    >;
  };
  await page.getByRole("button", { name: "Pausar", exact: true }).waitFor();
  await page.clock.fastForward(carrera.cruces.at(-1)!.reloj_ms + 1000);
  await expect(
    page.getByRole("button", { name: "Nueva carrera" }),
  ).toBeVisible();
  for (const [piloto, r] of Object.entries(carrera.resultado)) {
    const fila = page.locator('.torre li[data-piloto="' + piloto + '"]');
    await expect(fila.locator("button > span")).toHaveText(
      r.puesto === null ? "NC" : String(r.puesto).padStart(2, "0"),
    );
    if (r.puesto && r.puesto > 1 && r.brecha_ms != null)
      await expect(fila.locator("small")).toHaveText(
        "+" + (r.brecha_ms / 1000).toFixed(1),
      );
  }
});

test("el aviso de choque enfoca al afectado y la cámara muestra la neutralización", async ({
  page,
}) => {
  const errores: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && /WebGLProgram|shader error/i.test(m.text()))
      errores.push(m.text());
  });
  await page.route("**/api/iniciar-monza", async (ruta) => {
    const response = await ruta.fetch({
      postData: { ...ruta.request().postDataJSON(), semilla: 14 },
    });
    await ruta.fulfill({ response });
  });
  await page.goto("/");
  await expect(page.locator(".mandos-directo option[value=tv]")).toBeEnabled({
    timeout: 30000,
  });
  await page.clock.install();
  const salida = page.waitForResponse((r) =>
    r.url().endsWith("/api/iniciar-monza"),
  );
  await page.getByRole("button", { name: "Iniciar carrera" }).click();
  const carrera = await (await salida).json();
  await page.getByRole("button", { name: "Pausar", exact: true }).waitFor();
  const golpe = carrera.avisos.find(
    (a: { tipo: string }) => a.tipo === "choque",
  );
  const ver = page.getByRole("button", {
    name: "Ver a " + golpe.piloto + " en pista",
  });
  await expect(ver).toBeHidden();
  await page.clock.fastForward(golpe.reloj_ms + 500);
  await expect(ver).toBeVisible();
  await ver.click();
  await expect(page.getByLabel("Seguir a", { exact: true })).toHaveValue(
    golpe.piloto,
  );
  await expect(page.getByLabel("Cámara", { exact: true })).toHaveValue("tv");
  await expect(page.locator(".bandera-tv")).toHaveText("Bandera amarilla");
  await page.clock.fastForward(1800);
  await expect(page.locator(".televisor")).toContainText(golpe.piloto);
  expect(errores).toEqual([]);
});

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
      .locator(".cine canvas:not([aria-hidden])")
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
