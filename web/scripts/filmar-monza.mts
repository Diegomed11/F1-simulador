/** Filma el visor sin modificar el motor. El reloj de Playwright fija el intervalo entre fotogramas. */
import { chromium } from "@playwright/test";
import { mkdtemp, mkdir, rm } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const origen = process.argv[2] ?? "http://127.0.0.1:3000";
const salida = resolve(process.argv[3] ?? "assets/vistas");
await mkdir(salida, { recursive: true });
const frames = await mkdtemp(join(tmpdir(), "pitwall-emision-"));
const navegador = await chromium.launch({
  args: process.platform === "win32" ? ["--use-angle=d3d11"] : [],
});
let i = 0,
  instante = 0;
try {
  const p = await navegador.newPage({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  });
  const errores: string[] = [];
  p.on("pageerror", (e) => errores.push(e.message));
  p.on("console", (m) => {
    if (m.type() === "error") errores.push(m.text());
  });
  await p.goto(origen);
  await p.locator(".cambiar-camara:enabled").waitFor({ timeout: 120000 });
  await p.evaluate(() => document.fonts.ready);
  await p.getByRole("button", { name: "Seleccionar a HAM" }).click();
  await p.mouse.move(0, 0);
  const tocar = async (nombre: string) =>
    p
      .getByRole("button", { name: nombre, exact: true })
      .evaluate((e) => (e as HTMLButtonElement).click());
  await p.clock.install({ time: new Date("2024-09-01T13:00:00Z") });
  await p.clock.pauseAt(new Date("2024-09-01T13:00:01Z"));
  async function avanzar(ms: number) {
    await p.clock.fastForward(ms);
    instante += ms;
  }
  async function rodar(n: number) {
    for (let j = 0; j < n; j++) {
      await avanzar(i % 3 === 0 ? 42 : i % 3 === 1 ? 42 : 41);
      await p.screenshot({
        path: join(frames, String(i++).padStart(5, "0") + ".jpg"),
        quality: 90,
      });
    }
    console.log("Emisión", i, "fotogramas", instante, "ms");
  }
  const ir = async (ms: number) => {
    if (ms > instante) await avanzar(ms - instante);
  };
  // Se acortan los tramos sin sucesos. La web usa su primera semilla y su velocidad inicial.
  const respuesta = p.waitForResponse("**/api/iniciar-monza");
  await tocar("Iniciar carrera");
  const carrera = await (await respuesta).json();
  await p.getByRole("button", { name: "Pausar", exact: true }).waitFor();
  await rodar(72);
  for (const tipo of ["choque", "averia"]) {
    const aviso = carrera.avisos.find((e: { tipo: string }) => e.tipo === tipo);
    await ir(Math.floor(aviso.reloj_ms / 16) - 1000);
    await rodar(102);
    if (tipo === "averia") {
      await p.screenshot({ path: join(salida, "directo-monza.png") });
    }
  }
  await ir(Math.floor(carrera.cruces.at(-1).reloj_ms / 16) - 1400);
  await rodar(96);
  if (errores.length) throw Error(errores.join("\n"));
} finally {
  await navegador.close();
}
const video = spawnSync(
  process.env.FFMPEG ?? "ffmpeg",
  [
    "-hide_banner",
    "-loglevel",
    "error",
    "-y",
    "-framerate",
    "24",
    "-i",
    join(frames, "%05d.jpg"),
    "-c:v",
    "libx264",
    "-pix_fmt",
    "yuv420p",
    "-crf",
    "18",
    "-preset",
    "medium",
    "-movflags",
    "+faststart",
    join(salida, "monza-en-directo.mp4"),
  ],
  { stdio: "inherit" },
);
if (video.status !== 0)
  throw Error(
    "FFmpeg no codificó el vídeo. Se conservan los fotogramas en " + frames,
  );
await rm(frames, { recursive: true, force: true });
