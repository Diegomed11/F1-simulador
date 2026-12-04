/** Requiere la web y FastAPI en marcha. Guarda los mismos fondos que utiliza la vista sin WebGL. */
import { chromium } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import type { Cruce } from "../app/monza/trayectorias.ts";

const origen = process.argv[2] ?? "http://127.0.0.1:3000";
const destino = new URL("../public/vistas/", import.meta.url);
await mkdir(destino, { recursive: true });
const navegador = await chromium.launch({
  args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
});
try {
  const pagina = await navegador.newPage({
    viewport: { width: 1380, height: 920 },
    deviceScaleFactor: 1,
  });
  // El fondo conserva las referencias de curva. Los monoplazas se proyectan por separado en cada cuadro.
  await pagina.route("**/api/gran-premio", async (route) => {
    const response = await route.fetch(),
      datos = await response.json();
    const referencia: Cruce = {
      ...datos.cruces[0],
      piloto: "",
      reloj_ms: 60000,
      parcial_ms: 60000,
    };
    await route.fulfill({ response, json: { ...datos, cruces: [referencia] } });
  });
  await pagina.goto(new URL("/monza/estrategias", origen).href);
  await pagina.locator(".cine canvas").waitFor();
  await pagina.locator(".cine [role=status]").waitFor({ state: "hidden" });
  await pagina.locator(".repeticion input[type=range]").fill("10000");
  for (const [nombre, w, h] of [
    ["horizontal", 1100, 640],
    ["vertical", 450, 540],
  ] as const) {
    await pagina.addStyleTag({
      content: `.monza .cine{position:fixed!important;top:0;left:0;z-index:999;width:${w}px!important;height:${h}px!important}.cine>div:not(.lienzo){display:none!important}`,
    });
    await pagina.waitForFunction(
      ([w, h]) => {
        const c = document.querySelector<HTMLCanvasElement>(".cine canvas");
        return c?.width === w && c?.height === h;
      },
      [w, h],
    );
    const captura = await pagina.locator(".cine .lienzo").screenshot();
    const webp = await pagina.evaluate(async (base64) => {
      const img = new Image();
      img.src = "data:image/png;base64," + base64;
      await img.decode();
      const canvas = document.createElement("canvas");
      canvas.width = img.width;
      canvas.height = img.height;
      canvas.getContext("2d")!.drawImage(img, 0, 0);
      return canvas.toDataURL("image/webp", 0.93).split(",")[1];
    }, captura.toString("base64"));
    await writeFile(
      new URL("parque-" + nombre + ".webp", destino),
      Buffer.from(webp, "base64"),
    );
  }
} finally {
  await navegador.close();
}
