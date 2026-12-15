/** Guarda las dos vistas fotográficas que se ven mientras se inicializa el visor interactivo. */
import { chromium } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";

const origen = process.argv[2] ?? "http://127.0.0.1:3000";
const destino = new URL("../public/vistas/", import.meta.url);
await mkdir(destino, { recursive: true });
const navegador = await chromium.launch();
try {
  const pagina = await navegador.newPage({
    viewport: { width: 1380, height: 920 },
    deviceScaleFactor: 1,
  });
  await pagina.goto(new URL("/archivo/monza", origen).href);
  const visor = pagina.locator(".atlas-monza");
  await visor.locator("canvas:not([aria-hidden])").waitFor();
  await visor.locator("[role=status]").waitFor({ state: "hidden" });
  for (const [nombre, w, h] of [
    ["horizontal", 1100, 640],
    ["vertical", 450, 540],
  ] as const) {
    await visor.evaluate(
      (e, [w, h]) => {
        const s = (e as HTMLElement).style;
        s.position = "fixed";
        s.inset = "0";
        s.zIndex = "10";
        s.setProperty("width", w + "px", "important");
        s.setProperty("height", h + "px", "important");
      },
      [w, h],
    );
    await pagina.addStyleTag({
      content:
        ".atlas-monza .cartografia,.atlas-monza .credito-mapa{visibility:hidden}",
    });
    await pagina.waitForFunction(
      ([w, h]) => {
        const c = document.querySelector<HTMLCanvasElement>(
          ".atlas-monza canvas",
        );
        return c?.width === w && c.height === h;
      },
      [w, h],
    );
    await pagina.evaluate(
      () =>
        new Promise<void>((r) =>
          requestAnimationFrame(() => requestAnimationFrame(() => r())),
        ),
    );
    const png = await visor.screenshot();
    const base64 = await pagina.evaluate(async (datos) => {
      const img = new Image();
      img.src = "data:image/png;base64," + datos;
      await img.decode();
      const canvas = document.createElement("canvas");
      canvas.width = img.width;
      canvas.height = img.height;
      canvas.getContext("2d")!.drawImage(img, 0, 0);
      return canvas.toDataURL("image/webp", 0.86).split(",")[1];
    }, png.toString("base64"));
    await writeFile(
      new URL("parque-" + nombre + ".webp", destino),
      Buffer.from(base64, "base64"),
    );
  }
} finally {
  await navegador.close();
}
