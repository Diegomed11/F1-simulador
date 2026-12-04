import { Object3D, OrthographicCamera, Vector3 } from "three";
import { encuadrarMapa } from "./escena-monza";
import {
  leerRutas,
  situarParrilla,
  type Inscrito,
  type Cruce,
  type PosicionEnPista,
} from "./trayectorias";

type Guia = { nombre: string; pos: number[]; datos: Record<string, unknown> };
export async function mapaLigero(
  host: HTMLElement,
  signal: AbortSignal,
  estado: () => {
    inscritos: Inscrito[];
    porPiloto: Map<string, Cruce[]>;
    tiempo: number;
    piloto: string;
    mojado: boolean;
  },
  color: (equipo: string) => string,
  progreso: Map<string, PosicionEnPista>,
) {
  const respuesta = await fetch("/models/guias_monza.json", { signal });
  if (!respuesta.ok) throw Error("No se pudieron leer las guías del circuito.");
  const guias: Guia[] = await respuesta.json(),
    root = new Object3D();
  for (const g of guias) {
    const nodo = new Object3D();
    nodo.name = g.nombre;
    nodo.position.fromArray(g.pos);
    nodo.userData = g.datos;
    root.add(nodo);
  }
  const rutas = leerRutas(root),
    contorno = rutas.sectores.flatMap((s) => s.puntos);
  const fondos = await Promise.all(
    ["horizontal", "vertical"].map(async (lado) => {
      const img = new Image();
      img.src = "/vistas/parque-" + lado + ".webp";
      await img.decode();
      const cam = new OrthographicCamera();
      encuadrarMapa(cam, img.width, img.height, contorno);
      return { img, cam };
    }),
  );
  signal.throwIfAborted();
  const lienzo = document.createElement("canvas");
  host.append(lienzo);
  lienzo.style.cssText = "display:block;width:100%;height:100%";
  const ctx = lienzo.getContext("2d")!,
    v = new Vector3();
  function pintar() {
    const { inscritos, porPiloto, tiempo, piloto, mojado } = estado();
    const w = host.clientWidth,
      h = host.clientHeight;
    if (w <= 0 || h <= 0) return;
    const dpr = Math.min(devicePixelRatio, 2);
    if (
      lienzo.width !== Math.round(w * dpr) ||
      lienzo.height !== Math.round(h * dpr)
    ) {
      lienzo.width = Math.round(w * dpr);
      lienzo.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const { img, cam } = fondos[w / h < 1.08 ? 1 : 0],
      escala = Math.min(w / img.width, h / img.height),
      a = img.width * escala,
      b = img.height * escala;
    ctx.fillStyle = "#4a605e";
    ctx.fillRect(0, 0, w, h);
    ctx.drawImage(img, (w - a) / 2, (h - b) / 2, a, b);
    if (mojado) {
      ctx.fillStyle = "rgba(40,61,72,.18)";
      ctx.fillRect(0, 0, w, h);
    }
    const xy = (p: Vector3) => {
      v.copy(p).project(cam);
      return [w / 2 + (v.x * a) / 2, h / 2 - (v.y * b) / 2];
    };
    const poses = situarParrilla(rutas, inscritos, porPiloto, tiempo);
    for (const [i, p] of poses.entries()) {
      if (!p) continue;
      const f = inscritos[i];
      progreso.set(f.piloto, p);
      const [x, y] = xy(p.p),
        [fx, fy] = xy(p.p.clone().add(p.direccion)),
        seleccion = f.piloto === piloto;
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(Math.atan2(fy - y, fx - x));
      ctx.fillStyle = "#1b272b";
      for (const eje of [-2, 1]) ctx.fillRect(eje, -2, 1.4, 4);
      ctx.fillStyle = color(f.equipo);
      ctx.fillRect(-3, -1, 6, 2);
      ctx.restore();
      if (seleccion) {
        ctx.fillStyle = "#152a2d";
        ctx.fillRect(x - 16, y - 17, 32, 13);
        ctx.fillStyle = "#fff";
        ctx.font = "bold 10px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(f.piloto, x, y - 7);
      }
    }
  }
  const resize = new ResizeObserver(pintar);
  resize.observe(host);
  signal.addEventListener(
    "abort",
    () => {
      resize.disconnect();
      lienzo.remove();
    },
    { once: true },
  );
  pintar();
  return pintar;
}
