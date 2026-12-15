import { expect, test } from "@playwright/test";

test("la vista aérea usa la maqueta de Blender y conserva el encuadre al cargar", async ({
  page,
}) => {
  const recursos: string[] = [];
  page.on("request", (r) => recursos.push(new URL(r.url()).pathname));
  const glb = page.waitForResponse("**/models/maqueta_monza.glb");
  await page.goto("/archivo/monza");
  const modelo = await glb;
  expect(modelo.ok()).toBeTruthy();
  const bytes = await modelo.body();
  const datos = JSON.parse(
    bytes.toString("utf8", 20, 20 + bytes.readUInt32LE(12)),
  );
  const piezas = datos.nodes.filter(
    (n: { extras?: { solo_panorama?: boolean } }) => n.extras?.solo_panorama,
  );
  expect(piezas).toHaveLength(6);
  await expect(page.locator(".atlas-monza .cartografia")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Todo Monza" }),
  ).toHaveAttribute("aria-pressed", "true");
  expect(recursos.some((r) => r.startsWith("/models/parque"))).toBe(false);
});

test("una descarga lenta de los modelos permite dar la salida y acercar el mapa", async ({
  page,
}) => {
  const planta = page.waitForResponse("**/models/maqueta.webp");
  let liberar!: () => void;
  const permiso = new Promise<void>((ok) => {
    liberar = ok;
  });
  await page.route("**/models/*.glb", async (ruta) => {
    await permiso;
    await ruta.continue();
  });
  try {
    await page.goto("/", { waitUntil: "domcontentloaded" });
    expect((await planta).ok()).toBeTruthy();
    const salir = page.getByRole("button", { name: "Iniciar carrera" });
    await expect(salir).toBeEnabled({ timeout: 20000 });
    await salir.click();
    await page.getByRole("button", { name: "Acercar mapa" }).click();
    const zoom = page.getByLabel("Aumento del mapa");
    await expect(zoom).not.toHaveText("1×");
    await expect(page.locator(".televisor time")).not.toHaveText("0:00.000");
    await expect(page.locator(".cambiar-camara")).toBeDisabled();
    liberar();
    await expect(page.locator(".cambiar-camara")).toBeEnabled({
      timeout: 30000,
    });
    await expect(zoom).toHaveText("1.6×");
    await expect(page.locator(".torre li")).toHaveCount(20);
    await expect(page.locator(".cine .credito-mapa")).toHaveCount(0);
  } finally {
    liberar();
  }
});

test("la cámara se puede explorar antes de salir y durante la carrera", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Ver circuito", exact: true })
    .click({ timeout: 25000 });
  const aumento = page.getByLabel("Aumento del mapa");
  const panel = page.locator(".cine .exploracion"),
    reloj = page.locator(".televisor time");
  await expect(aumento).toBeVisible({ timeout: 25000 });
  await expect(aumento).toHaveText("1×");
  const rect = await panel.boundingBox();
  const x = rect!.x + rect!.width * 0.55,
    y = rect!.y + rect!.height * 0.46;
  await page.mouse.move(x, y);
  await page.mouse.wheel(0, -360);
  await expect(aumento).not.toHaveText("1×");
  const marco = () => panel.screenshot();
  const acercado = await marco();
  await page.mouse.down();
  await page.mouse.move(x - 70, y + 35, { steps: 6 });
  await page.mouse.up();
  expect((await marco()).equals(acercado)).toBeFalsy();
  await panel.focus();
  await page.keyboard.press("Home");
  await expect(aumento).toHaveText("1×");
  await page.getByRole("button", { name: "Acercar mapa" }).click();
  await expect(aumento).toHaveText("1.6×");
  await page.setViewportSize({ width: 1100, height: 790 });
  await expect(aumento).toHaveText("1.6×");
  await expect(reloj).toHaveText("0:00.000");
  await page.getByRole("button", { name: "Iniciar carrera" }).click();
  await expect(
    page.getByRole("button", { name: "Pausar", exact: true }),
  ).toBeVisible({ timeout: 30000 });
  await expect(reloj).not.toHaveText("0:00.000");
  await page.getByRole("button", { name: "Pausar", exact: true }).click();
  const detenido = await reloj.innerText();
  await page
    .getByRole("button", { name: "Ver circuito completo", exact: true })
    .click();
  await expect(aumento).toHaveText("1×");
  await expect(reloj).toHaveText(detenido);
  await expect(page.locator(".torre li")).toHaveCount(20);
});

test("la pantalla completa conserva el encuadre al volver al muro", async ({
  page,
}) => {
  await page.goto("/monza/carrera");
  await page
    .getByRole("button", { name: "Ver circuito", exact: true })
    .click({ timeout: 25000 });
  await page
    .getByRole("button", { name: "Acercar mapa" })
    .click({ timeout: 25000 });
  await expect(page.getByLabel("Aumento del mapa")).toHaveText("1.6×");
  await page
    .getByRole("button", { name: "Pantalla completa", exact: true })
    .click();
  await expect
    .poll(() =>
      page.evaluate(() =>
        document.fullscreenElement?.classList.contains("cine"),
      ),
    )
    .toBe(true);
  await page
    .getByRole("button", { name: "Salir de pantalla completa" })
    .click();
  await expect
    .poll(() => page.evaluate(() => document.fullscreenElement === null))
    .toBe(true);
  await expect(page.getByLabel("Aumento del mapa")).toHaveText("1.6×");
});

test("perder WebGL en carrera conserva el reloj y la clasificación en el mapa ligero", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator(".cambiar-camara")).toBeEnabled({ timeout: 30000 });
  await page.getByRole("button", { name: "Iniciar carrera" }).click();
  await page.getByRole("button", { name: "Pausar", exact: true }).waitFor();
  await expect(page.locator(".televisor time")).not.toHaveText("0:00.000");
  const salida = await page.locator(".televisor time").innerText();
  const cambio = await page
    .locator(".cine canvas:not([aria-hidden])")
    .evaluate((e) => {
      const ext = (e as HTMLCanvasElement)
        .getContext("webgl2")
        ?.getExtension("WEBGL_lose_context");
      if (!ext) return false;
      ext.loseContext();
      return true;
    });
  test.skip(!cambio, "El navegador ya abrió directamente la vista sin WebGL.");
  await expect(page.locator(".cambiar-camara")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "Acercar mapa" }),
  ).toBeVisible();
  await expect(page.locator(".televisor time")).not.toHaveText(salida);
  await page.getByRole("button", { name: "Acercar mapa" }).click();
  await expect(page.getByLabel("Aumento del mapa")).toHaveText("1.6×");
  await page.getByRole("button", { name: "Seleccionar a SAI" }).click();
  await expect(page.locator(".televisor")).toContainText("SAI");
  await expect(page.locator(".torre li")).toHaveCount(20);
});

test("la pinza funciona en móvil sin WebGL y sigue dibujando los coches", async ({
  browser,
  baseURL,
}) => {
  const context = await browser.newContext({
    baseURL,
    viewport: { width: 393, height: 852 },
    hasTouch: true,
    isMobile: true,
  });
  try {
    await context.addInitScript(() => {
      Object.defineProperty(document, "fullscreenEnabled", {
        value: false,
        configurable: true,
      });
      const previo = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (
        this: HTMLCanvasElement,
        tipo: string,
        ...args: unknown[]
      ) {
        return tipo.includes("webgl")
          ? null
          : Reflect.apply(previo, this, [tipo, ...args]);
      } as typeof previo;
    });
    const p = await context.newPage();
    await p.goto("/");
    const salida = p.getByRole("button", { name: "Iniciar carrera" });
    await expect(salida).toBeEnabled();
    const panel = p.locator(".cine .lienzo");
    await panel.scrollIntoViewIfNeeded();
    const r = (await panel.boundingBox())!,
      x = r.x + r.width * 0.5,
      y = r.y + r.height * 0.44;
    const cdp = await context.newCDPSession(p);
    const puntos = (ancho: number) => [
      { x: x - ancho, y, id: 1 },
      { x: x + ancho, y, id: 2 },
    ];
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchStart",
      touchPoints: puntos(36),
    });
    for (const z of [47, 60, 74])
      await cdp.send("Input.dispatchTouchEvent", {
        type: "touchMove",
        touchPoints: puntos(z),
      });
    await cdp.send("Input.dispatchTouchEvent", {
      type: "touchEnd",
      touchPoints: [],
    });
    await expect(p.getByLabel("Aumento del mapa")).not.toHaveText("1×");
    await p
      .getByRole("button", { name: "Pantalla completa", exact: true })
      .click();
    await expect(p.locator(".cine")).toHaveAttribute("data-ampliada", "true");
    await p
      .getByRole("button", { name: "Salir de pantalla completa", exact: true })
      .click();
    await expect(p.locator(".cine")).not.toHaveAttribute(
      "data-ampliada",
      "true",
    );
    await expect(p.locator(".cambiar-camara")).toHaveCount(0);
    await salida.click();
    await expect(p.locator(".televisor time")).not.toHaveText("0:00.000");
    await expect(p.locator(".torre li")).toHaveCount(20);
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(393);
  } finally {
    await context.close();
  }
});
