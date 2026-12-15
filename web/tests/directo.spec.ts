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

test("un choque cuenta en Poisson y la cámara muestra la neutralización", async ({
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
      postData: { ...ruta.request().postDataJSON(), semilla: 949531 },
    });
    await ruta.fulfill({ response });
  });
  await page.goto("/");
  await expect(page.locator(".cambiar-camara")).toBeEnabled({
    timeout: 30000,
  });
  await page.getByRole("button", { name: "16×" }).click();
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
  await expect(page.locator(".poisson .dato")).toHaveText("0 incidentes");
  await page.clock.fastForward(Math.ceil(golpe.reloj_ms / 16) + 50);
  await expect(page.locator(".sucesos")).toContainText(
    "Choque de " + golpe.piloto,
  );
  await expect(page.locator(".aviso-pista")).toHaveText(
    "Poisson · Choque de ALO",
  );
  await expect(page.locator(".poisson .dato")).toHaveText("1 incidente");
  await expect(page.locator(".markov .dato")).toHaveText("0 averías");
  await page
    .getByRole("button", { name: "Seleccionar a " + golpe.piloto })
    .click();

  await expect(
    page.getByRole("button", { name: "Ver circuito", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".bandera-tv")).toHaveText("Bandera amarilla");
  await page.clock.fastForward(1800);
  await expect(page.locator(".televisor")).toContainText(golpe.piloto);
  expect(errores).toEqual([]);
});

test("la carrera automática se recupera en pausa sin revelar sucesos futuros", async ({
  page,
}) => {
  await page.goto("/");
  const iniciar = page.getByRole("button", { name: "Iniciar carrera" });
  await expect(iniciar).toBeEnabled({ timeout: 20000 });
  await expect(page.locator("select,nav,form")).toHaveCount(0);
  await expect(page.locator(".camara-actual b")).toHaveText("Cámara de pista");
  await expect(page.locator(".cine")).not.toContainText("AGEA");
  const creditos = page.getByRole("link", { name: "Ortofoto © AGEA 2024" });
  await expect(creditos).toBeHidden();
  await page.getByRole("button", { name: "Créditos del circuito" }).click();
  await expect(creditos).toBeVisible();
  await page.getByRole("button", { name: "Cerrar" }).click();
  await expect(creditos).toBeHidden();
  await expect(page.locator(".cine .exploracion")).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page).toHaveTitle(/F1 simulador/);
  await expect(page.getByRole("img", { name: "F1 simulador" })).toBeVisible();
  await expect(
    page.getByText(/PitWall|Riesgo elevado|Semilla 949531/i),
  ).toHaveCount(0);
  expect((await page.locator(".televisor").boundingBox())!.height).toBeLessThan(
    50,
  );
  await page.setViewportSize({ width: 1280, height: 720 });
  await expect(
    page.getByRole("button", { name: "Seleccionar a PER" }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("button", { name: "64×" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page.clock.install();
  const consulta = page.waitForResponse("**/api/iniciar-monza");
  await iniciar.click();
  const respuesta = await consulta;
  expect(respuesta.request().postDataJSON()).toEqual({ semilla: 949531 });
  const carrera = await respuesta.json();
  expect(carrera.ambiente).toHaveLength(53);
  const pausa = page.getByRole("button", { name: "Pausar", exact: true });
  await pausa.waitFor();
  await expect(page.locator(".markov")).toContainText("Operativo");
  await expect(page.locator(".sucesos")).not.toContainText("PER");
  await page.clock.fastForward(
    Math.ceil(carrera.resultado.PER.pista_ms / 64) + 200,
  );
  await pausa.click();
  await expect(page.locator(".markov .dato")).toHaveText("1 avería");
  await expect(page.locator(".aviso-pista")).toHaveText(
    "Markov · Avería de PER",
  );
  await expect(page.locator(".markov")).toContainText("Retiro por avería");
  // En pausa se añade el botón de repetición y el de salida ocupa más espacio.
  for (const width of [320, 390, 768, 1024, 1280]) {
    await page.setViewportSize({ width, height: 720 });
    const consola = page.locator(".consola");
    expect(
      await consola.evaluate((e) => e.scrollWidth - e.clientWidth),
    ).toBeLessThanOrEqual(1);
    await expect(page.getByRole("button", { name: "64×" })).toBeInViewport({
      ratio: 1,
    });
  }
  const tiempo = await page.locator(".televisor time").textContent();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Continuar carrera" }),
  ).toBeEnabled({ timeout: 20000 });
  await expect(page.locator(".televisor time")).toHaveText(tiempo!);
  await expect(page.locator(".televisor")).toContainText("PER");
  await expect(page.locator(".markov .dato")).toHaveText("1 avería");
  await expect(page.getByRole("button", { name: "64×" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await page.getByRole("button", { name: "Continuar carrera" }).click();
  await page.clock.fastForward(80000);
  await expect(page.locator(".poisson .dato")).toHaveText("7 incidentes");
  await expect(page.locator(".sucesos")).toContainText("Ganador");
  const nueva = page.waitForResponse("**/api/iniciar-monza");
  await page.getByRole("button", { name: "Nueva carrera" }).click();
  expect((await nueva).request().postDataJSON()).toEqual({});
  await expect(pausa).toBeVisible();
  await expect(page.locator(".numero-vuelta")).toContainText("01");
  await pausa.click();
  await page.getByRole("button", { name: "Ver circuito", exact: true }).click();
  const repetir = page.waitForResponse("**/api/iniciar-monza");
  await page.getByRole("button", { name: "Repetir demo" }).click();
  expect((await repetir).request().postDataJSON()).toEqual({ semilla: 949531 });
  await expect(pausa).toBeVisible();
  await expect(page.locator(".camara-actual b")).toHaveText("Cámara de pista");
  await page.clock.fastForward(8000);
  await expect(page.locator(".televisor strong")).toHaveText(
    /TV · (?!PER)[A-Z]{3}/,
  );
  await expect(page.locator(".markov")).toContainText("PER");
  await expect(page.locator(".sucesos")).toContainText("Choque de ALO");
  await expect(page.locator(".sucesos")).toContainText("PER abandona");
});

for (const url of ["/monza", "/monza/estrategias", "/laboratorio"]) {
  test(
    "el acceso anterior " + url + " abre solo la carrera",
    async ({ page }) => {
      await page.goto(url);
      await expect(page).toHaveURL(/\/$/);
      await expect(
        page.getByRole("button", { name: "Iniciar carrera" }),
      ).toBeVisible();
      await expect(page.locator("select, nav, form")).toHaveCount(0);
    },
  );
}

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
  await expect(page.locator(".cambiar-camara")).toHaveCount(0);
  const titulo = await page
    .getByRole("heading", { name: /Gran Premio/ })
    .boundingBox();
  const panel = await page.locator(".puesto-mando").boundingBox();
  expect(titulo!.y + titulo!.height).toBeLessThanOrEqual(panel!.y);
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

test("las tablas pausan el reloj y muestran solo los sorteos observados", async ({
  page,
}) => {
  await page.goto("/");
  const abrir = page.getByRole("button", { name: "Ver cálculos" });
  await expect(abrir).toBeDisabled();
  await page.clock.install();
  await page.getByRole("button", { name: "Iniciar carrera" }).click();
  await page.getByRole("button", { name: "Pausar", exact: true }).waitFor();
  await abrir.click();
  const dialogo = page.getByRole("dialog");
  const reloj = page.locator(".televisor time");
  const t = await reloj.textContent();
  await page.clock.fastForward(9000);
  await expect(reloj).toHaveText(t!);
  await expect(dialogo).not.toContainText("0.999974");
  await expect(dialogo.locator("option")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Continuar carrera" }).click();
  await page.clock.fastForward(7550);
  await abrir.click();
  const tabla = dialogo.getByRole("table", { name: "Distribución de Poisson" });
  await expect(tabla.locator("tr[data-elegida=true] th")).toHaveText("1");
  await expect(dialogo).toContainText("0.854806");
  await expect(dialogo).toContainText("0.999974");
  await expect(dialogo.locator(".pasos-cadena li")).toHaveCount(6);
  await expect(dialogo.locator(".cadena .resultado-sorteo")).toContainText(
    "Operativo → Retirado",
  );
  await dialogo
    .getByRole("button", { name: "Vuelta 1 de PER, Operativo" })
    .click();
  await expect(dialogo.locator(".cadena .resultado-sorteo")).toContainText(
    "Operativo → Operativo",
  );
  await dialogo.getByLabel("Vuelta del líder").selectOption("1");
  await expect(tabla.locator("tr[data-elegida=true] th")).toHaveText("0");
  await page.setViewportSize({ width: 320, height: 700 });
  expect(await dialogo.evaluate((e) => e.scrollWidth - e.clientWidth)).toBe(0);
  await dialogo.getByRole("button", { name: "Cerrar" }).click();
  await expect(
    page.getByRole("button", { name: "Continuar carrera" }),
  ).toBeVisible();
});
