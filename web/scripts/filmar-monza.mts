/** Filma el visor sin modificar el motor. El reloj de Playwright fija el intervalo entre fotogramas. */
import { chromium } from "@playwright/test";
import { mkdtemp, mkdir, rm } from "node:fs/promises";
import { spawnSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { Object3D } from "three";
import {
  leerRutas,
  situar,
  type Cruce,
  type Inscrito,
} from "../app/monza/trayectorias.ts";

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
  await p.route("**/api/iniciar-monza", async (route) => {
    const response = await route.fetch({
      postData: { ...route.request().postDataJSON(), semilla: 42 },
    });
    await route.fulfill({ response });
  });
  await p.goto(origen);
  await p.waitForFunction(
    () =>
      document.querySelector<HTMLOptionElement>(
        '.mandos-directo [value="seguir"]',
      )?.disabled === false,
    null,
    { timeout: 120000 },
  );
  await p.evaluate(() => document.fonts.ready);
  const opciones = p.getByLabel("Enfocar zona del circuito"),
    camara = p.getByLabel("Cámara", { exact: true });
  const cine = p.locator(".cine");
  const elegir = async (selector: typeof camara, valor: string) =>
    selector.evaluate((e, v) => {
      const s = e as HTMLSelectElement;
      s.value = v;
      s.dispatchEvent(new Event("change", { bubbles: true }));
    }, valor);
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
  await rodar(26);
  await elegir(opciones, "Recta y boxes");
  await rodar(46);
  await tocar("Acercar mapa");
  await rodar(15);
  await tocar("Girar mapa");
  await rodar(19);
  await cine.screenshot({ path: join(salida, "boxes-aereos.png") });
  await elegir(opciones, "Puente del óvalo");
  await rodar(31);
  await tocar("Cambiar inclinación");
  await rodar(35);
  await elegir(opciones, "Todo Monza");
  await rodar(26);
  await tocar("Iniciar carrera");
  await p
    .getByRole("button", { name: "Pausar", exact: true })
    .waitFor({ timeout: 45000 });
  instante = 0;
  await rodar(64);
  await elegir(camara, "seguir");
  await rodar(62);
  await cine.screenshot({ path: join(salida, "salida-monza.png") });
  await elegir(camara, "lateral");
  await rodar(64);
  await ir(16000);
  await elegir(camara, "tv");
  await rodar(61);
  await ir(27650);
  await elegir(camara, "mapa");
  await rodar(33);
  await cine.screenshot({ path: join(salida, "parque-monza.png") });
  await elegir(opciones, "Seguir piloto");
  await rodar(48);
  await ir(89050);
  await rodar(25);
  await elegir(p.getByLabel("Orden de boxes"), "INTERMEDIATE");
  await p.screenshot({ path: join(salida, "directo-monza.png") });
  const radio = p.waitForResponse((r) => r.url().endsWith("/api/orden-monza"));
  await tocar("Enviar orden");
  const transferencia = await radio;
  if (!transferencia.ok()) throw Error(await transferencia.text());
  const c = (await transferencia.json()) as {
    cruces: Cruce[];
    inscritos: Inscrito[];
  };
  await rodar(34);
  await ir(101000);
  await elegir(camara, "seguir");
  await rodar(62);
  const guiado = await p.request.get(
    new URL("/models/guias_monza.json", origen).href,
  );
  const raiz = new Object3D();
  for (const a of await guiado.json()) {
    const o = new Object3D();
    o.name = a.nombre;
    o.userData = a.datos;
    o.position.fromArray(a.pos);
    raiz.add(o);
  }
  const rutas = leerRutas(raiz),
    pasos = c.cruces.filter((c) => c.piloto === "LEC"),
    lec = c.inscritos.find((f) => f.piloto === "LEC")!;
  const entrada = pasos.find((c) => c.vuelta === 2 && c.sector === 3)!,
    fin = pasos.find((c) => c.vuelta === 3 && c.sector === 1)!;
  let servicio = 0;
  for (
    let ms = entrada.reloj_ms - entrada.parcial_ms;
    ms < fin.reloj_ms;
    ms += 90
  ) {
    const pos = situar(rutas, pasos, ms, lec.cajon, lec.equipo);
    if (pos && pos.servicioFase > 0) {
      servicio = Math.floor(pos.servicioInicio);
      break;
    }
  }
  if (!servicio) throw Error("La orden no produjo la parada esperada.");
  await elegir(camara, "tv");
  await ir(servicio - 1100);
  await rodar(65);
  await cine.screenshot({ path: join(salida, "servicio-monza.png") });
  await rodar(66);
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
